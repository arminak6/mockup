# Mockup Studio backend

FastAPI uses AWS Bedrock Converse to return a complete HTML/CSS/JavaScript
prototype. An optional first call reads project documents and produces a
design brief. The UI previews and downloads the generated prototype. The
application keeps no chat history, database, or generated-file storage.

New mockups use `template/index.html`, `template/css/styles.css`, and
`template/js/app.js` as the design reference. The backend sends these files with
each generation and asks the model to adapt the layout, components, and content
to the brief. The generated HTML uses inline styles and plain JavaScript so the
template's Bootstrap and CDN dependencies are unnecessary. Template source counts
toward model input usage. Edits continue from the current mockup's HTML.

Generation instructions request plain inline JavaScript with working local
navigation, toggles, filters, detail panels, and forms using sample data. State
stays in memory; no frameworks, external assets, APIs, storage, or real
geolocation are needed. Location controls simulate a demo territory selection.
Only actions requiring unavailable live services should be disabled and explained.
Illustrative SVG maps should use `xMidYMid meet` or a responsive viewBox to keep
all markers inside short/tall previews, without floating controls covering them.

The frontend runs generated code in an opaque-origin nested sandbox with
`allow-scripts allow-forms`, without `allow-same-origin`. Trusted CSP policies
block network requests and external frame navigation. A fixed `about:srcdoc`
base keeps fragment links local while preserving their attributes for scripts.
The API removes optional suggestion metadata and returns the prototype HTML.
The frontend can also apply local
text/color edits without calling this API or AWS; accepted downloads include those
scoped settings and their small persistence script. Model-edit instructions
preserve saved text/colors and require updating matching rules when changing them.
Older static results need
regeneration; this change does not automatically implement missing event handlers.

## Endpoints

- `GET /health`: HTTP liveness; no AWS calls and no guarantee of model access.
- `GET /api/models` lists the mockup models and document readers without an AWS call.
- `POST /api/mockups`: generate with the selected model.
- `POST /api/mockups/document-brief` extracts project requirements with the selected document reader.
- `POST /api/mockups/edits`: propose a selected-part or whole-mockup edit using the selected model.
- `GET /docs`: interactive OpenAPI documentation.

Request:

```json
{
  "prompt": "Crea un mockup mobile BEALERT con mappa, EPoI, meteo e Inbox.",
  "model": "sonnet-5.5"
}
```

The prompt is trimmed and must contain 1-8,000 characters. Model defaults to
`sonnet-5.5`. Unknown models and extra request fields receive HTTP 422.
The optional `document_brief` accepts 1–36,000 characters from the reader.
The user's prompt takes precedence over conflicting document requirements.
Both generation and edit requests accept an optional `effort` field.
Use `low`, `medium`, or `high` to guide adaptive thinking, or
`adaptive` to use the selected model's default effort. Omitting the field
uses `BEDROCK_EFFORT`, which defaults to `medium`.

Successful response:

```json
{
  "format": "html",
  "title": "BEALERT",
  "html": "<!doctype html><html><head><title>BEALERT</title></head><body>...</body></html>",
  "model": "sonnet-5.5",
  "model_name": "Claude Sonnet 5.5",
  "model_id": "eu.anthropic.claude-sonnet-5-5",
  "region": "eu-central-1",
  "routing": "geographic",
  "elapsed_seconds": 15.2,
  "usage": {"input_tokens": 700, "output_tokens": 4000},
  "suggestions": [
    {"label": "Improve text contrast", "instruction": "Improve small text contrast throughout the current prototype while preserving its layout."}
  ],
  "cost": {
    "currency": "USD",
    "is_estimate": true,
    "input_usd": "0.00154000",
    "output_usd": "0.04400000",
    "total_usd": "0.04554000",
    "input_rate_per_million": "2.2000",
    "output_rate_per_million": "11.0000",
    "rates_as_of": "2026-11-11"
  }
}
```

Usage is the token count reported by AWS. The optional `cost` object estimates
standard inference cost in USD; decimal amounts are JSON strings to retain
precision. It is null if usage counters are missing or cache usage is present.
Reasoning blocks are excluded from the HTML response, but reasoning tokens are
already included in AWS output-token usage and therefore in the estimate.
Truncated, refused,
or incomplete output is an error rather than a successful preview.

Both generation and edit responses include `suggestions`, an array of 0–2 objects
with `label` (1–80 characters) and `instruction` (1–1,000 characters). The prompt
asks for useful, non-repeated UI improvements in the prototype's language, with
none allowed. The same Converse response contains the HTML and an inert
`<script type="application/json" data-mockup-suggestions>[...]</script>` block.
`backend/suggestions.py` extracts/validates/deduplicates the metadata and removes
it from the HTML. Missing or malformed suggestions become an empty array; no
extra inference, retry or hardcoded fallback suggestions are used. The normal
AWS usage/cost includes all response tokens, including this metadata.

The frontend applies a clicked suggestion through the existing whole-mockup
edit contract, using the visible Edit model, Edit effort, and current accepted HTML. It is a
normal paid model request. Accept/Undo and version-associated fresh suggestions
are managed by the frontend; there is no automatic update or server-side history.

`backend/pricing.py` maintains the rate snapshot and applies the Claude
inference profile's routing multiplier (global 1.0, geographic 1.1). Base input/output
rates per million tokens are Sonnet 2/10 USD, Opus 4/20 USD, Haiku 0.10/0.50 USD,
and Fable 8/40 USD. Haiku's higher tier is applied above 100,000 input tokens.
Nova Lite uses the source region's rates, including 0.078/0.312 USD per million
input/output tokens in Frankfurt. Regions outside the rate table show an
unavailable estimate.
Refresh the table when published rates change. See
[model pricing](https://platform.claude.com/docs/en/about-claude/pricing) and
[AWS Bedrock pricing](https://aws.amazon.com/bedrock/pricing/).
The estimate excludes taxes, discounts, and hosting. Errors include usage and
cost when the provider returned token counts before the error. The UI preserves
known costs even when a later step's estimate is unavailable.

Errors use `{"error":{"code":"...","message":"..."}}`. Important codes:
`model_access_denied`, `retention_required`, `credentials_invalid`,
`model_configuration`, `rate_limited`, `generation_timeout`, `output_truncated`,
`model_refused`, `invalid_output`, `backend_configuration`, `template_unavailable`,
`service_unavailable`, `backend_busy`, `invalid_documents`, and
`document_read_failed`.
Provider error messages and credentials are never returned. The frontend maps
these codes to fixed, actionable messages.

### Project documents

Send `{"model":"nova-lite","documents":[{"format":"pdf","data":"<base64>"}]}`
to the document-brief endpoint. The supported readers are `nova-lite` and
`haiku-5.5`. Upload up to five `pdf`, `docx`, or UTF-8 `txt` files with a
combined decoded size of 4 MiB. Word and text files have a limit of 100,000
extracted characters each. The backend sends PDFs as Bedrock document inputs
and extracts body text locally from Word and text files. Use PDF to preserve
visual content for the reader. Local extraction has no separate fee.

Both readers use a 9,000-token output cap. To enable adaptive thinking for
Haiku, include `"extended_thinking": true` in the document-brief request.
The field defaults to `false`. When enabled, reasoning and brief text
share the output budget. The cost estimate includes all reported output tokens.

The endpoint returns `model`, `brief`, `usage`, and `cost`. Use `brief` as
`document_brief` in the generation request. The Streamlit session can reuse
its latest brief for the same files, reader, and thinking setting. The mockup
generator gets the extracted brief.

`service_unavailable` specifically means AWS returned HTTP 503
(`ServiceUnavailableException`), indicating transient provider demand/capacity.
The UI suggests waiting and manually retrying or selecting another model. This
does not trigger an automatic model switch, region change, or paid retry.

## Editing contract

`POST /api/mockups/edits` accepts:

For selected-part edits, `scope` defaults to `"selected"` and `selection` is required
(existing clients can continue to omit `scope`):

```json
{
  "source_html": "<!doctype html><html><body><button id=\"save\">Save</button></body></html>",
  "selection": {
    "selector": "#save",
    "tag": "button",
    "text": "Save",
    "html": "<button id=\"save\">Save</button>"
  },
  "instruction": "Make only this button green and label it Continue.",
  "model": "sonnet-5.5"
}
```

For general edits, set `scope` to `"whole"` and omit `selection` (or use null):

```json
{
  "scope": "whole",
  "source_html": "<!doctype html><html><body><h1>Current app</h1></body></html>",
  "instruction": "Use a dark theme throughout and add a Settings screen with working navigation.",
  "model": "sonnet-5.5"
}
```

Whole-mockup edits revise the supplied document across relevant screens/styles;
they do not start a new generation. A selection with `scope: "whole"`, a missing
selection with `scope: "selected"`, or an unknown scope receives HTTP 422 before
inference. Source, instruction and model validation apply equally to both modes.

Both scopes accept an optional `project_context` object with `prompt` and
optional `document_brief`. The original values use the same size limits as
generation. The model receives them as reference material, follows the latest
edit instruction, and uses the current accepted HTML as the starting point.
The frontend keeps the original context for the current mockup in its session.
Suggested improvements use the same checkbox as manual edits.

The response schema, routing, usage/cost calculation, concurrency limits, token
budget, safe errors, and no-retry rule are the same as generation. Source HTML
must be a complete document within 2 MiB; instruction is trimmed and limited to
1–4,000 characters. Selection limits are 2,000 characters for the locator, 80
for the tag, 500 for text and 16,000 for the DOM snapshot. Extra fields and
invalid values receive HTTP 422 without model invocation.

The model receives the whole source and, for selected edits, runtime context, with explicit
instructions to minimize changes, preserve unrelated IDs/handlers, and return
the complete updated HTML. A dynamic element can be changed through its source
template/data rather than by inserting the runtime snapshot. Item additions and
removals must update the actual data/renderer and visible item count; added map
points need working details and must fit alongside existing points rather than
being cropped by SVG slice. Output is probabilistic; preserving every unrelated
detail cannot be guaranteed.

The backend is stateless: accepting, undoing and maintaining up to ten prior
versions happen only in the frontend session, with no inference calls. A failed
edit preserves the accepted document. The frontend adds each request's estimate
to the workspace total and keeps those costs through Accept and Undo.

## Models and routing

With the existing Frankfurt configuration, defaults are:

| UI choice / API key | Bedrock inference profile |
| --- | --- |
| `sonnet-5.5` | `eu.anthropic.claude-sonnet-5-5` |
| `opus-5.5` | `eu.anthropic.claude-opus-5-5` |
| `haiku-5.5` | `eu.anthropic.claude-haiku-5-5` |
| `fable-5.2` | `global.anthropic.claude-fable-5-2` |

There is no automatic model or region fallback. Explicit server settings
`BEDROCK_SONNET_REGION` and `BEDROCK_SONNET_PROFILE_ID` can override routing;
equivalent `OPUS`, `HAIKU`, and `FABLE` settings are supported. Profile overrides
must reference the same selected model. These variables are passed by Compose
and can be set in root `.env`. Changes require recreating the backend container.

EU and US source regions select their geographic prefix by default for the
first three models. Other source regions select global profiles unless
explicitly overridden. Not all profiles exist in every source region; check
AWS's current catalogue when changing region. Fable defaults to global routing.

## AWS credentials and access

The existing root `aws_credentials.json` is read only by the backend. Supported
fields are `aws_access_key_id`, `aws_secret_access_key`, optional
`aws_session_token`, and `region_name` or `region`. Standard uppercase AWS key
names and STS `AccessKeyId` / `SecretAccessKey` / `SessionToken` are also accepted.
`AWS_REGION` overrides the file's region when explicitly set.

Docker mounts this file read-only at `/run/secrets/aws_credentials.json`; it is
excluded from both image build contexts and from version control. For local
Python runs, the default file is at the repository root. Override its location
with `AWS_CREDENTIALS_FILE`. Restart the backend after rotating credentials,
including expired temporary session tokens.

The caller needs `bedrock:InvokeModel` on the selected inference profiles and
their destination foundation models. First use can also require AWS Marketplace
permissions and Anthropic's first-time use-case submission. See
[AWS model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html).

Fable additionally requires an AWS review retention opt-in. Prompts and outputs
may be retained for up to 30 days. On 2026-11-11, with the user's approval, the
Frankfurt account mode was changed from `inherit` to `aws_review`. AWS applies
retention per model; this permission does not force the other three models to
retain traffic or change their normal data-handling rules. The UI selects a
model only, without rewriting account settings on each request.

If retention permission is later removed, the application reports
`retention_required`. The application itself does **not** alter account-level
retention or IAM settings. See
[Fable's model requirements](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-fable-5-2.html)
and [AWS retention controls](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html).

## Runtime controls

| Variable | Default | Meaning |
| --- | --- | --- |
| `BEDROCK_MAX_TOKENS` | `64000` | Output budget, including model reasoning; maximum `64000` |
| `BEDROCK_TIMEOUT_SECONDS` | `300` | Standard AWS SDK read timeout in seconds, maximum `900` |
| `BEDROCK_EFFORT` | `medium` | `low`, `medium`, or `high` adaptive effort |

Generation and edits at effective High effort have a minimum SDK read timeout
of 600 seconds. Adaptive uses the published model default, High for Sonnet 5.5
and Fable 5.2 and Medium for Opus 5.5 and Haiku 5.5. SDK read timeouts log the
model, elapsed time, and configured timeout.

Sampling parameters are omitted for compatibility with the four models. There
are no automatic inference retries. At most two generations run concurrently
per backend process; excess requests receive HTTP 429. Keep the frontend timeout
longer than the backend read timeout. Local-only HTTP ports are published by
Compose; add authentication and deployment controls before exposing it remotely.

The output budget includes reasoning and HTML combined. A detailed mockup can
hit this limit before the HTML is complete; the backend then reports
`output_truncated`. The default was increased to 64,000 after Opus reached the
earlier 16,000 limit and Haiku subsequently reached the 32,000 setting. Existing
explicit environment overrides still take precedence. Generation instructions
favor reusable code and simple SVG to avoid unnecessary output growth while
preserving the requested features. Charges depend on tokens actually generated.
No automatic continuation or paid retry is performed, and incomplete HTML is
never presented as a successful result.

Truncation warnings log only the model key, configured budget, returned output
token count, and visible-text character count. They never log the prompt,
generated code, or model reasoning. AWS documents that Haiku's thinking counts
toward this shared output budget; see
[adaptive thinking](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html)
and [Haiku's supported limits](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html).

## Run locally

From the repository root in an activated Python 3.10+ environment:

```sh
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

## Verification snapshot - 2026-11-11

Real requests through Docker generated HTML successfully with all four models.
The full BEALERT brief was verified with Sonnet; shorter example briefs were
verified with the other models. Fable initially returned `retention_required`.
After the approved Frankfurt `aws_review` opt-in, a Fable request completed with
HTTP 200 and returned HTML, usage, and a cost estimate. No IAM changes were made.
Ignored QA outputs are under `codex_helper/live_checks/` and
`codex_helper/fable_activation/`, not application history.

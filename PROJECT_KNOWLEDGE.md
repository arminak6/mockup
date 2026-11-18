# Project Knowledge

## Purpose and current state
- Mockup generator with selected/whole model edits, 0–2 optional AI improvements and free local text/colors; Streamlit UI and FastAPI / AWS Bedrock backend.
- User chooses Sonnet 5.5 (default), Opus 5.5, Haiku 5.5, or Fable 5.2.
- All four models generated real HTML; BEALERT verified with Sonnet/Haiku. Fable retention opt-in enabled with user approval.
- Docker Compose starts both services. UI: localhost:8501; API/docs: localhost:8000/docs.

## Architecture and data flow
- `frontend/app.py`: accepted HTML, one model/local proposal, 10-version Undo, source/download/latest cost. Scope defaults selected; whole also works in Mobile. Scope switch preserves draft/clears selection; pending edits lock scope/model. Shared propose_edit handles manual/suggestion requests. Edit model stays outside the buffered form so suggestion clicks use the visible choice. Clear resets all state/cost, Sonnet, Personalize and selected scope.
- `frontend/api_client.py`: one POST `/api/mockups` or `/api/mockups/edits`; validates model/response/context. Edits send full accepted HTML/instruction; selected includes DOM locator/snapshot, whole sends scope=whole without selection. Legacy selected payloads remain valid.
- `frontend/preview.py`: opaque sandbox (`allow-scripts allow-forms`, no same-origin). CSP blocks network/navigation; about:srcdoc base preserves local fragment links/JS selectors. Preview instrumentation never alters source/downloads.
- `frontend/assets/preview.js` and preview.css: eight resize handles, keyboard arrows, dimensions/Reset. Personalize fits column width, height 240–1200px; height=content follows it. Mobile 390×568 fits narrow screens. Resize preserves runtime; presets reset size; hidden tabs ignore zero widths.
- `frontend/editor_preview.py` and assets/editor_bridge.js: V2 component, trusted outer iframe/opaque child; bounded capabilities checked by hash/channel/source window. Register per runtime; trigger properties must not have persistent defaults. Stable layout positions (permanent proposal-status container) preserve running iframes.
- `frontend/assets/selection.js`: preview-only highlights, Escape, Select parent, computed colors and up to 20 direct text nodes (index/text, 4000 chars each). Captures prevent prototype activation. Extra capabilities travel separately from the strict AI selection schema; no selection helpers in exports.
- `frontend/local_controls.py`: text/segment editor, 8-color palette/custom picker; `text_changes`/`color_changes` stage one proposal without HTTP/AWS. Accepted HTML stays live while rules update it. Preview text stages a draft; local Accept/Undo share model-edit history.
- `frontend/local_edits.py`: HTML settings serializer, unique-ID/nth-of-type locators, 2 MiB cap. `colors.py`/`texts.py`: 200 rules each, persisted JSON/runtime pairs. color_runtime.js handles !important/dynamic nodes; text_runtime.js changes Text.data, preserving markup/events/spacing. Undo restores originals. Backgrounds flatten gradients/images; placeholders, raster/canvas/CSS text need model edits.
- `frontend/demo.py` and `frontend/assets/demo.html`: optional, explicitly fixed demo via server-side UI_MODE=demo; no AWS calls and model selector disabled. UI_MODE=api is the default; mode is no longer selected in the UI.
- `backend/app.py`: health/catalogue, generation and `/api/mockups/edits`. Scope defaults selected (selection required); whole omits selection (null allowed). Mismatches/unknown scopes/extra fields reject before inference. Complete source <=2 MiB; instruction 1–4000 chars; selection locator/tag/text/HTML caps 2000/80/500/16000.
- `backend/models.py`: four-model allowlist; EU profiles from Frankfurt for Sonnet/Opus/Haiku, global Fable profile; explicit per-model routing overrides must preserve model identity.
- `backend/config.py`: reads credentials and configuration without exposing secrets.
- `backend/generator.py`: one Converse call, adaptive medium effort, two slots, no retries/fallbacks. Common preservation/full-HTML edit prompt plus selected/whole guidance; saved text/color overrides updated when changed. Rejects incomplete/truncated/refused output; excludes reasoning. Same response includes optional suggestion metadata.
- `backend/suggestions.py`: extracts/removes inert data-mockup-suggestions JSON script, validates/deduplicates 0–2 label/instruction pairs (80/1000 chars). Missing/malformed metadata yields []; no fallback suggestions or extra inference. API response suggestions field; frontend parses bounded immutable suggestions independently.
- `backend/pricing.py`: Decimal AWS usage estimates (including reasoning), routing multipliers global 1.0/geographic 1.1; 2026-11-11 rates. Haiku >100K tier; missing/unsupported/cache usage unpriced. Rate table: backend/README.md.
- Responses include model/profile/region/route, elapsed time, usage and optional decimal-string cost. Backend stateless; accepted/proposed/Undo versions are session-local. No chat history/billing total.

## Important paths
- `docker-compose.yml`: backend/frontend builds, health dependency, loopback-only ports, backend-only read-only credential mount.
- `backend/requirements.txt`, `backend/Dockerfile`; corresponding frontend runtime files.
- `backend/README.md`: API contract, routing, credentials, operational controls, access prerequisites.
- `.env.example`: Compose settings; Python runs use terminal environment variables rather than loading `.env`.
- `requirements-dev.txt`, `backend/tests/`, `frontend/tests/`: maintained non-billable checks using fake credentials and simulated AWS responses.
- `frontend/tests/test_preview_browser.py`: isolated Chromium interactions, resizing/state, sandbox/navigation, text/color restoration and dynamic exports. Uses installed Chrome/Edge or PREVIEW_BROWSER_EXECUTABLE; skips without a browser.
- `aws_credentials.json`: backend-only secret, never printed, modified, copied into images, or exposed to the UI.
- `codex_helper/`: ignored QA. element_editing/ covers fake-HTTP/browser model/text/color editing; element_editing_live/ and map_addition_live/ hold prior real Sonnet edits.
- `.gitignore` excludes credentials, environments, caches, and `/codex_helper/`.

## Commands
- `docker compose up --build` or `docker compose up --build -d`; `docker compose down` to stop.
- `python -m pip install -r backend/requirements.txt -r frontend/requirements.txt`
- `python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`
- `python -m streamlit run frontend/app.py` from repository root in a separate terminal.
- `python -m pip install -r requirements-dev.txt`
- `python -m pytest backend/tests frontend/tests -q`
- `docker compose config --quiet`

## Dependencies and environment
- Python >=3.10; Docker Python 3.12 slim; unprivileged users in both images.
- Pinned direct dependencies: Streamlit 1.65.0, FastAPI 0.162.4, Uvicorn 0.54.0, boto3 1.44.0.
- Configured AWS region is Frankfurt (`eu-central-1`), read from the credentials file unless AWS_REGION is explicitly set.
- Sonnet `eu.anthropic.claude-sonnet-5-5`; Opus `eu.anthropic.claude-opus-5-5`; Haiku `eu.anthropic.claude-haiku-5-5`; Fable `global.anthropic.claude-fable-5-2`.
- Backend credentials mount: `/run/secrets/aws_credentials.json`; local default: root file. Restart backend after credential rotation.
- Defaults: UI_MODE=api; frontend Docker URL http://backend:8000; local URL http://localhost:8000.
- Frontend timeout 330s; AWS read timeout 300s; default/max output 64000 tokens including reasoning, medium effort. BEDROCK_MAX_TOKENS overrides take precedence.
- Prompt max 8000 characters. Backend HTML cap 2 MiB; frontend response cap 5 MiB.
- Per-model BEDROCK_SONNET/OPUS/HAIKU/FABLE_REGION and PROFILE_ID settings are forwarded by Compose. Empty overrides fall back to defaults.

## Conventions and invariants
- Keep UI independent of backend implementation and AWS credentials; HTTP communication only.
- One chosen model per submission; no silent substitutions, region fallback, or automatic inference retries.
- Suggestion buttons are optional whole edits against accepted HTML using Edit model; normal cost/review. Fresh suggestions belong to each AI version; pending proposals disable them, Undo restores prior ones. Local edits request none and retire stale suggestions on acceptance. Demo has none. Suggestion metadata never enters source/downloads; its tokens count in normal AWS usage.
- Accept promotes pending HTML, saving the previous version (max 10). Undo discards a proposal or restores a version. Failed edits preserve accepted HTML. Preview/source show proposals; downloads remain accepted. Accepted version changes reload demo state; local text/color preview/rollback does not.
- Latest inference cost is independent of displayed version: local text/colors/Accept/Undo leave it unchanged. Failed/unpriceable requests show Unavailable; local validation preserves cost. Demo/Clear shows zero. Includes reasoning, excludes taxes/discounts/hosting; no session billing total.
- Selection/text/colors/resizing/review never invoke a model. Selection/local edits are API Personalize only; whole model edits also work in Mobile. Exports include intentional text/color rules/runtime, never selection/resize helpers. No persistent history/database.
- Self-contained interactive HTML/CSS/JavaScript with inline SVG/data images and in-memory state. No external frameworks, storage, image-generation model, real map service, geolocation, or live PP2 integration. Location controls simulate demo territory selection; live service actions stay explicitly unavailable.
- No account retention or IAM policy changes without explicit user approval.
- Root was not a Git working tree at initial inspection; do not assume Git metadata exists.

## Known limitations and next work
- Fable Frankfurt `aws_review` was approved (up to 30-day retention/AWS review). Other models keep normal policies. Never rewrite this account setting from model selection; no IAM changes made.
- Fable previously returned provider HTTP 503 despite valid access/retention. Dedicated service_unavailable code distinguishes it from activation failures; recovery remains untested and retries/model changes are manual.
- CUA/shell sandbox launches fail with Windows setup refresh errors; approved escalated shell works. QA uses local Playwright/isolated headless Chrome, never the user's browser profile.
- Test suite emits one third-party Starlette/httpx deprecation warning; all checks pass.
- Model edits can affect shared styles/layout. Local locators without stable IDs follow DOM position; text rules follow child-node index, so reordering may change targets. SVG slice can hide markers; prompts require full map fit and actual data additions.
- Add authentication and deployment controls before exposing the loopback-only services externally.

## Recent decisions
- Output budget reached 64000 after Opus/Haiku truncation. Compact-code guidance/count-only diagnostics; no paid automatic continuation.

## User notes (preserve verbatim)

## Last verified
- 2026-11-12: checked generator/suggestion parser/API schema, frontend client/app/local state, tests and READMEs. Full suite: 219 passed, one third-party warning. Both rebuilt Docker services healthy; no credential/routing/retention changes.
- Browser + fake HTTP passed 0–2 suggestions, visible model choice, one-click whole edit/current source, refreshed proposals, Accept/Undo/downloads, Mobile and failed-edit recovery. Prior selection/local text/colors also passed. Seven fake requests, no AWS/JS errors. Helper verify_element_editing.py; codex_helper/element_editing/ summary and improvement-suggestions.png.
- One live Sonnet generation returned valid HTML and zero suggestions (allowed), 11.67s, estimated USD 0.02067340; no separate suggestion request. QA: codex_helper/suggestions_live/ and verify_suggestions_live.py.
- Prior Sonnet edit preserved unrelated content/handlers; map edit added 3 EPoI, yielding 8 EPoI + 2 stations visible/clickable at 720×980 and 720×430. QA: codex_helper/element_editing_live/ and map_addition_live/.

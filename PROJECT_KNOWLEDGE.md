# Project Knowledge

## Purpose and current state
- Mockup generator with selected-part/whole-mockup model editing and free local text/colors; Streamlit UI and FastAPI / AWS Bedrock backend.
- User chooses Sonnet 5.5 (default), Opus 5.5, Haiku 5.5, or Fable 5.2.
- All four models generated real HTML; BEALERT verified with Sonnet/Haiku. Fable retention opt-in enabled with user approval.
- Docker Compose starts both services. UI: localhost:8501; API/docs: localhost:8000/docs.

## Architecture and data flow
- `frontend/app.py`: generation, accepted HTML, one model/local proposal (legacy color supported), 10-version Undo, source/download/latest cost. Edit scope defaults to selected; whole needs no selection and also works in Mobile. Scope switch clears selection, preserves draft, makes no inference; pending edits lock scope. Clear resets state/cost, model Sonnet, Personalize and selected scope.
- `frontend/api_client.py`: one POST `/api/mockups` or `/api/mockups/edits`; validates model/response/context. Edits send full accepted HTML/instruction; selected includes DOM locator/snapshot, whole sends scope=whole without selection. Legacy selected payloads remain valid.
- `frontend/preview.py`: opaque sandbox (`allow-scripts allow-forms`, no same-origin). CSP blocks network/navigation; about:srcdoc base preserves local fragment links/JS selectors. Preview instrumentation never alters source/downloads.
- `frontend/assets/preview.js` and preview.css: eight resize handles, keyboard arrows, dimensions and Reset. Personalize fits column width, height 240–1200px; Streamlit height=content follows it. Mobile 390×568, width-constrained on narrow screens. Resizing preserves runtime; presets/new results reset sizes. Hidden tabs ignore zero widths.
- `frontend/editor_preview.py` and assets/editor_bridge.js: V2 component for API Personalize, trusted outer iframe/opaque child, bounded selection/color messages checked by hash/channel/source window. Register in current runtime; trigger properties must not have persistent defaults. Keep layout positions stable (proposal status has a permanent container) to avoid remounting a running preview.
- `frontend/assets/selection.js`: preview-only highlights, Escape, Select parent, computed colors and up to 20 direct text nodes (index/text, 4000 chars each). Captures prevent prototype activation. Extra capabilities travel separately from the strict AI selection schema; no selection helpers in exports.
- `frontend/local_controls.py`: left-column text/segment editor and 8-color palette/custom picker; no HTTP/AWS calls. `text_changes`/`color_changes` stage one combined proposal. Accepted HTML stays the live iframe base; bounded rules update it without resetting runtime. Preview text stages a draft. Accept local changes/Undo local preview share model-edit history; finish local proposals before model edits.
- `frontend/local_edits.py`: shared HTML settings parser/serializer, conservative unique-ID/nth-of-type selectors and 2 MiB cap. `colors.py`/`texts.py` validate up to 200 rules each. Accepted HTML adds JSON/runtime pairs. assets/color_runtime.js handles !important/dynamic nodes; assets/text_runtime.js updates direct Text.data safely, preserving child markup/events/spacing. Undo restores originals. Background changes flatten images/gradients; input placeholders, raster/canvas and CSS-generated text require model edits.
- `frontend/demo.py` and `frontend/assets/demo.html`: optional, explicitly fixed demo via server-side UI_MODE=demo; no AWS calls and model selector disabled. UI_MODE=api is the default; mode is no longer selected in the UI.
- `backend/app.py`: health/catalogue, generation and `/api/mockups/edits`. Scope defaults selected (selection required); whole omits selection (null allowed). Mismatches/unknown scopes/extra fields reject before inference. Complete source <=2 MiB; instruction 1–4000 chars; selection locator/tag/text/HTML caps 2000/80/500/16000.
- `backend/models.py`: four-model allowlist; EU profiles from Frankfurt for Sonnet/Opus/Haiku, global Fable profile; explicit per-model routing overrides must preserve model identity.
- `backend/config.py`: reads credentials and configuration without exposing secrets.
- `backend/generator.py`: one Converse call, adaptive medium effort, two slots, no retries/fallbacks. Common preservation/full-HTML edit prompt plus selected/whole guidance. Whole revises relevant screens/styles/navigation without starting from scratch; selected stays scoped. Saved text/color overrides must be updated when changed. Rejects incomplete/truncated/refused output; excludes reasoning.
- `backend/pricing.py`: Decimal estimates from AWS usage (including reasoning) and profile routing (global 1.0, geographic 1.1); rates verified 2026-11-11. Includes Haiku's >100K input tier; missing/unsupported/cache usage is unpriced. Rate table and refresh guidance: backend/README.md.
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
- Frontend timeout 330 seconds; AWS read timeout 300 seconds; default/max output budget 64000 tokens including reasoning; effort medium. Explicit BEDROCK_MAX_TOKENS overrides still take precedence.
- Prompt max 8000 characters. Backend HTML cap 2 MiB; frontend response cap 5 MiB.
- Per-model BEDROCK_SONNET/OPUS/HAIKU/FABLE_REGION and PROFILE_ID settings are forwarded by Compose. Empty overrides fall back to defaults.

## Conventions and invariants
- Keep UI independent of backend implementation and AWS credentials; HTTP communication only.
- One chosen model per submission; no silent substitutions, region fallback, or automatic inference retries.
- Accept promotes pending HTML, saving the previous version (max 10). Undo discards a proposal or restores a version. Failed edits preserve accepted HTML. Preview/source show proposals; downloads remain accepted. Accepted version changes reload demo state; local text/color preview/rollback does not.
- Latest inference cost is independent of displayed version: local text/colors/Accept/Undo leave it unchanged. Failed/unpriceable requests show Unavailable; local validation preserves cost. Demo/Clear shows zero. Includes reasoning, excludes taxes/discounts/hosting; no session billing total.
- Selection/text/colors/resizing/review never invoke a model. Selection/local edits are API Personalize only; whole model edits also work in Mobile. Exports include intentional text/color rules/runtime, never selection/resize helpers. No persistent history/database.
- Self-contained interactive HTML/CSS/JavaScript with inline SVG/data images and in-memory state. No external frameworks, storage, image-generation model, real map service, geolocation, or live PP2 integration. Location controls simulate demo territory selection; live service actions stay explicitly unavailable.
- No account retention or IAM policy changes without explicit user approval.
- Root was not a Git working tree at initial inspection; do not assume Git metadata exists.

## Known limitations and next work
- Frankfurt retention mode `aws_review` was explicitly approved for Fable (up to 30-day retention and potential AWS review). The other three models keep their normal policies; retention remains model-specific. Never change this shared account setting from model selection. No IAM changes were made.
- Fable previously returned provider HTTP 503 despite valid access/retention. Dedicated service_unavailable code distinguishes it from activation failures; recovery remains untested and retries/model changes are manual.
- CUA and shell sandbox launches fail with Windows setup refresh errors; approved escalated shell execution works. Browser checks use project-local Playwright and isolated headless Chrome, without the user's browser profile.
- Test suite emits one third-party Starlette/httpx deprecation warning; all checks pass.
- Model edits can affect shared styles/layout. Local locators without stable IDs follow DOM position; text rules follow child-node index, so reordering may change targets. SVG slice can hide markers; prompts require full map fit and actual data additions.
- Add authentication and deployment controls before exposing the loopback-only services externally.

## Recent decisions
- Output budget grew 16000 -> 32000 after Opus truncation, then 64000 after Haiku. Compact-code guidance and count-only diagnostics supplement the cap; no automatic paid continuation.

## User notes (preserve verbatim)

## Last verified
- 2026-11-12: checked app/API client, backend edit schema/endpoint/scope prompts, tests and READMEs. Full suite: 181 passed, one existing third-party warning. No AWS calls or credential/routing/retention changes for whole-mockup editing.
- Both rebuilt Docker services healthy; deployed OpenAPI exposes selected/whole scope and health returns ok.
- Real browser + fake HTTP workflow passed selected/whole editing, model choice, current accepted source, draft preservation on scope switches, Mobile, cost/Accept/Undo, accepted-only downloads and Clear. Existing local text/color/runtime checks also passed; 5 fake HTTP requests, zero AWS calls/JS errors. Helper verify_element_editing.py; screenshots (whole-proposal.png, whole-edit-mobile.png) and summary: codex_helper/element_editing/.
- Prior live checks remain valid: selected Sonnet button edit preserved unrelated content/handlers; map edit added 3 EPoI, yielding 8 EPoI + 2 stations fully visible/clickable at 720×980 and 720×430. Artifacts: codex_helper/element_editing_live/ and map_addition_live/. Existing results need a new edit to apply revised map guidance.

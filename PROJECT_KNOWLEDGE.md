# Project Knowledge

## Purpose and current state
- Mockup generator and selected-element editor with a Streamlit UI and FastAPI / AWS Bedrock backend.
- User chooses Sonnet 5.5 (default), Opus 5.5, Haiku 5.5, or Fable 5.2.
- All four models generated real HTML; full BEALERT brief verified with Sonnet and Haiku. Fable's required retention opt-in is enabled with user approval.
- Docker Compose starts both services. UI: localhost:8501; API/docs: localhost:8000/docs.

## Architecture and data flow
- `frontend/app.py`: generation form; accepted result, one pending edit proposal and bounded 10-version Undo stack. Personalize/Mobile preview, source/download and latest-request USD estimate. No sidebar/example selector. Clear resets all editing state/cost, model to Sonnet and preview to Personalize. Old Desktop values migrate.
- `frontend/api_client.py`: one POST `/api/mockups` or `/api/mockups/edits`; validates model identity, response and bounded selection context; maps safe errors. Edits send full current HTML, selected DOM locator/snapshot and instruction to the chosen model.
- `frontend/preview.py`: escapes model HTML into an opaque sandbox (`allow-scripts allow-forms`, no same-origin access). Trusted CSP blocks network/remote navigation; about:srcdoc base preserves local fragment links and JS selectors. Preview transformations never alter source/downloads.
- `frontend/assets/preview.js` and preview.css: trusted wrapper controls for eight draggable borders/corners, keyboard resizing, actual viewport dimensions and Reset size. Personalize fits available width and allows 240–1200px viewport height; Streamlit height=content follows it. Mobile is fixed 390×568, width-constrained on narrow screens. Resizing preserves the running child without API calls; presets/new results reset dimensions. Hidden tabs preserve custom size.
- `frontend/editor_preview.py` and assets/editor_bridge.js: Streamlit V2 component for API Personalize previews; trusted outer iframe retains the opaque generated child. Current document hash/channel, exact source-window checks and bounded messages relay selections; stale/spoofed packets are ignored. Register the component in the current runtime (AppTest runtimes differ); trigger properties must not also have persistent defaults.
- `frontend/assets/selection.js`: preview-only click/hover highlight, Escape clear and Select parent; capture prevents normal prototype activation while selecting. Locators and runtime snapshots can describe dynamic elements. Instrumentation is never included in source/downloads.
- `frontend/demo.py` and `frontend/assets/demo.html`: optional, explicitly fixed demo via server-side UI_MODE=demo; no AWS calls and model selector disabled. UI_MODE=api is the default; mode is no longer selected in the UI.
- `backend/app.py`: FastAPI health/catalogue, generation and POST `/api/mockups/edits`, typed schemas and safe errors. Edit source is complete HTML <=2 MiB; instruction 1–4000 chars; selection locator/tag/text/HTML limits 2000/80/500/16000 chars. Extra fields rejected before inference.
- `backend/models.py`: four-model allowlist; EU profiles from Frankfurt for Sonnet/Opus/Haiku, global Fable profile; explicit per-model routing overrides must preserve model identity.
- `backend/config.py`: reads credentials and configuration without exposing secrets.
- `backend/generator.py`: generation/edit share one Bedrock Converse call, adaptive medium effort, two slots and no retries/fallbacks. Edit prompt requests full HTML with minimal scoped changes, preserving unrelated content/IDs/handlers; embedded source/selection are reference data. Rejects incomplete/truncated/refused output and excludes reasoning blocks.
- `backend/pricing.py`: Decimal estimates from AWS usage (including reasoning) and profile routing (global 1.0, geographic 1.1); rates verified 2026-11-11. Includes Haiku's >100K input tier; missing/unsupported/cache usage is unpriced. Rate table and refresh guidance: backend/README.md.
- Results include actual model/profile/region/route, elapsed time, AWS usage and optional decimal-string cost. Backend is stateless; only session-local accepted/proposed/Undo versions are held by the frontend. No chat history or running billing total.

## Important paths
- `docker-compose.yml`: backend/frontend builds, health dependency, loopback-only ports, backend-only read-only credential mount.
- `backend/requirements.txt`, `backend/Dockerfile`; corresponding frontend runtime files.
- `backend/README.md`: API contract, routing, credentials, operational controls, access prerequisites.
- `.env.example`: Compose settings; Python runs use terminal environment variables rather than loading `.env`.
- `requirements-dev.txt`, `backend/tests/`, `frontend/tests/`: maintained non-billable checks using fake credentials and simulated AWS responses.
- `frontend/tests/test_preview_browser.py`: isolated Chromium checks for navigation/interactions, all resize handles, responsive CSS/state preservation, reset, fixed Mobile, and blocked parent/network access. Uses installed Chrome/Edge or PREVIEW_BROWSER_EXECUTABLE; skips without a browser.
- `aws_credentials.json`: backend-only secret, never printed, modified, copied into images, or exposed to the UI.
- `codex_helper/`: ignored QA scripts/artifacts, not application history. Current editing checks: element_editing/ (fake HTTP/browser workflow) and element_editing_live/ (one real model edit). Older generation/retention/resize artifacts remain available.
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
- Accept changes promotes the pending proposal and saves the previous accepted result (max 10). Undo discards an unaccepted proposal or restores the prior accepted version, without inference. Failed edits preserve accepted HTML. Preview/source show the proposal; downloads remain accepted until promotion. Version changes reset prototype demo state.
- Latest generation/edit cost is independent of the displayed version: Accept/Undo never reset it or reverse charges. Local validation leaves it unchanged; failed/unpriceable requests show Unavailable. Demo/Clear shows zero. Estimates include output reasoning, exclude taxes/discounts/hosting, and are not a session billing total.
- Selection/resizing/review never invokes a model. Selection is available only in API Personalize mode; configured Demo remains inference-free. Source/downloads contain accepted model HTML without editor helpers. No persistent history/database.
- Self-contained interactive HTML/CSS/JavaScript with inline SVG/data images and in-memory state. No external frameworks, storage, image-generation model, real map service, geolocation, or live PP2 integration. Location controls simulate demo territory selection; live service actions stay explicitly unavailable.
- No account retention or IAM policy changes without explicit user approval.
- Root was not a Git working tree at initial inspection; do not assume Git metadata exists.

## Known limitations and next work
- Frankfurt retention mode `aws_review` was explicitly approved for Fable (up to 30-day retention and potential AWS review). The other three models keep their normal policies; retention remains model-specific. Never change this shared account setting from model selection. No IAM changes were made.
- Fable previously returned provider HTTP 503 despite valid access/retention. Dedicated service_unavailable code distinguishes it from activation failures; recovery remains untested and retries/model changes are manual.
- CUA and shell sandbox launches fail with Windows setup refresh errors; approved escalated shell execution works. Browser checks use project-local Playwright and isolated headless Chrome, without the user's browser profile.
- Test suite emits one third-party Starlette/httpx deprecation warning; all checks pass.
- Model edits may affect shared styles/layout; review before acceptance. Runtime selections can require template/data edits. SVG slice cropping can partly hide markers even when their centers remain clickable: an attached map has 5 EPoI + 2 stations, but only 4 EPoI are fully visible at 720×980. Using meet fits the full extent at tall/short sizes.
- Add authentication and deployment controls before exposing the loopback-only services externally.

## Recent decisions
- Output budget grew 16000 -> 32000 after Opus truncation, then 64000 after Haiku. Compact-code guidance and count-only diagnostics supplement the cap; no automatic paid continuation.
- Fable retention permission was enabled once after approval; other models keep normal policies and model selection never rewrites account settings.

## User notes (preserve verbatim)

## Last verified
- 2026-11-12: reviewed/updated backend edit schema/endpoint/generator, frontend API adapter/app/selection bridge/assets, root/backend READMEs and regression tests. Full suite: 121 passed, one existing third-party warning. Both rebuilt Docker services are healthy.
- Real browser + fake HTTP service: selection doesn't activate controls, Select parent and resizing work, spoofed selection ignored; propose/accept/undo, accepted-only downloads, latest cost preservation, failed-edit recovery and Clear passed without AWS calls. QA helper verify_element_editing.py; screenshots/summary under codex_helper/element_editing/.
- One real Sonnet edit via Docker changed only the chosen button's label/color; unrelated heading/text/button style and working counter were preserved. Complete HTML/usage/cost returned in 2.06s, estimate USD 0.00651860; no JS errors. QA: codex_helper/element_editing_live/ and verify_live_element_edit.py. No credential, routing, IAM or retention changes.
- 2026-11-12 map bug: attached source contains 5 EPoI + 2 stations, but SVG slice clips the fifth EPoI at 720×980 (center-only visibility checks missed partial clipping). Meet fits all markers. Prompt guidance now requires full map fit and real item additions in data/renderers; 26 generator tests passed and rebuilt backend is healthy. Original file/session untouched. QA: codex_helper/map_location_review/.
- Live Sonnet map edit: added 3 EPoI, yielding 8 EPoI + 2 stations fully visible/clickable at 720×980 and 720×430; no JS errors. Revised HTML/screenshots/usage/cost: codex_helper/map_addition_live/. Existing UI results need a new edit to apply revised guidance.

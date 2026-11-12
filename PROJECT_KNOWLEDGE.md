# Project Knowledge

## Purpose and current state
- Mockup generator with selected-element model editing and free local color editing; Streamlit UI and FastAPI / AWS Bedrock backend.
- User chooses Sonnet 5.5 (default), Opus 5.5, Haiku 5.5, or Fable 5.2.
- All four models generated real HTML; full BEALERT brief verified with Sonnet and Haiku. Fable's required retention opt-in is enabled with user approval.
- Docker Compose starts both services. UI: localhost:8501; API/docs: localhost:8000/docs.

## Architecture and data flow
- `frontend/app.py`: generation, accepted result, one pending proposal (`pending_kind`: model/color), 10-version Undo, Personalize/Mobile, source/download and latest-request estimate. Clear resets all state/cost, model to Sonnet and preview to Personalize. No sidebar/examples; old Desktop values migrate.
- `frontend/api_client.py`: one POST `/api/mockups` or `/api/mockups/edits`; validates model identity, response and bounded selection context; maps safe errors. Edits send full current HTML, selected DOM locator/snapshot and instruction to the chosen model.
- `frontend/preview.py`: opaque sandbox (`allow-scripts allow-forms`, no same-origin). CSP blocks network/navigation; about:srcdoc base preserves local fragment links/JS selectors. Preview instrumentation never alters source/downloads.
- `frontend/assets/preview.js` and preview.css: eight resize handles, keyboard arrows, dimensions and Reset. Personalize fits column width, height 240–1200px; Streamlit height=content follows it. Mobile 390×568, width-constrained on narrow screens. Resizing preserves runtime; presets/new results reset sizes. Hidden tabs ignore zero widths.
- `frontend/editor_preview.py` and assets/editor_bridge.js: V2 component for API Personalize, trusted outer iframe/opaque child, bounded selection/color messages checked by hash/channel/source window. Register in current runtime; trigger properties must not have persistent defaults. Keep layout positions stable (proposal status has a permanent container) to avoid remounting a running preview.
- `frontend/assets/selection.js`: preview-only click/hover highlight, Escape, Select parent and computed color capabilities. Selection captures prevent prototype activation. Color metadata travels separately from the strict AI selection schema; no selection helpers in exports.
- `frontend/color_controls.py`: left-column property selector, 8-color palette/custom picker; no HTTP/AWS calls. `color_changes` stages several targets/properties; accepted HTML remains the live iframe base while bounded preview rules update it. Local preview preserves runtime; Accept/Undo share model edit history. Finish color proposals before model edits.
- `frontend/colors.py` and assets/color_runtime.js: validate/merge up to 200 scoped rules, five properties and hex colors; preserve original source while adding one JSON/runtime pair for accepted exports. Conservative unique-ID/nth-of-type locators avoid shared classes. Runtime handles inline !important/dynamic recreation; Undo restores original colors/gradients. Background changes remove images/gradients; raster/canvas recoloring unsupported.
- `frontend/demo.py` and `frontend/assets/demo.html`: optional, explicitly fixed demo via server-side UI_MODE=demo; no AWS calls and model selector disabled. UI_MODE=api is the default; mode is no longer selected in the UI.
- `backend/app.py`: FastAPI health/catalogue, generation and POST `/api/mockups/edits`, typed schemas and safe errors. Edit source is complete HTML <=2 MiB; instruction 1–4000 chars; selection locator/tag/text/HTML limits 2000/80/500/16000 chars. Extra fields rejected before inference.
- `backend/models.py`: four-model allowlist; EU profiles from Frankfurt for Sonnet/Opus/Haiku, global Fable profile; explicit per-model routing overrides must preserve model identity.
- `backend/config.py`: reads credentials and configuration without exposing secrets.
- `backend/generator.py`: one Converse call, adaptive medium effort, two slots, no retries/fallbacks. Edit prompt requests full HTML/minimal changes, preserving unrelated content/IDs/handlers and saved color rules; matching color overrides must be updated for color changes. Source/selection are reference data. Rejects incomplete/truncated/refused output; excludes reasoning.
- `backend/pricing.py`: Decimal estimates from AWS usage (including reasoning) and profile routing (global 1.0, geographic 1.1); rates verified 2026-11-11. Includes Haiku's >100K input tier; missing/unsupported/cache usage is unpriced. Rate table and refresh guidance: backend/README.md.
- Results include actual model/profile/region/route, elapsed time, AWS usage and optional decimal-string cost. Backend is stateless; only session-local accepted/proposed/Undo versions are held by the frontend. No chat history or running billing total.

## Important paths
- `docker-compose.yml`: backend/frontend builds, health dependency, loopback-only ports, backend-only read-only credential mount.
- `backend/requirements.txt`, `backend/Dockerfile`; corresponding frontend runtime files.
- `backend/README.md`: API contract, routing, credentials, operational controls, access prerequisites.
- `.env.example`: Compose settings; Python runs use terminal environment variables rather than loading `.env`.
- `requirements-dev.txt`, `backend/tests/`, `frontend/tests/`: maintained non-billable checks using fake credentials and simulated AWS responses.
- `frontend/tests/test_preview_browser.py`: isolated Chromium interactions, resizing/state, sandbox/navigation, color scoping/restoration and dynamic SVG exports. Uses installed Chrome/Edge or PREVIEW_BROWSER_EXECUTABLE; skips without a browser.
- `aws_credentials.json`: backend-only secret, never printed, modified, copied into images, or exposed to the UI.
- `codex_helper/`: ignored QA, not application history. element_editing/ covers fake-HTTP/browser editing/colors; element_editing_live/ is a prior real model edit. map_addition_live/ holds the prior verified map correction.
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
- Accept promotes pending HTML and saves previous accepted result (max 10). Undo discards a proposal or restores a previous version. Failed edits preserve accepted HTML. Preview/source show proposed colors/model edits; downloads remain accepted. Applying accepted versions reloads demo state; local color preview/rollback does not.
- Latest inference cost is independent of displayed version: local colors/Accept/Undo leave it unchanged and never reverse charges. Failed/unpriceable requests show Unavailable; local validation preserves cost. Demo/Clear shows zero. Estimates include reasoning, exclude taxes/discounts/hosting; no session billing total.
- Selection/colors/resizing/review never invoke a model. Editing is API Personalize only; configured Demo stays inference-free. Accepted exports include intentional color rules/runtime, never preview selection/resize helpers. No persistent history/database.
- Self-contained interactive HTML/CSS/JavaScript with inline SVG/data images and in-memory state. No external frameworks, storage, image-generation model, real map service, geolocation, or live PP2 integration. Location controls simulate demo territory selection; live service actions stay explicitly unavailable.
- No account retention or IAM policy changes without explicit user approval.
- Root was not a Git working tree at initial inspection; do not assume Git metadata exists.

## Known limitations and next work
- Frankfurt retention mode `aws_review` was explicitly approved for Fable (up to 30-day retention and potential AWS review). The other three models keep their normal policies; retention remains model-specific. Never change this shared account setting from model selection. No IAM changes were made.
- Fable previously returned provider HTTP 503 despite valid access/retention. Dedicated service_unavailable code distinguishes it from activation failures; recovery remains untested and retries/model changes are manual.
- CUA and shell sandbox launches fail with Windows setup refresh errors; approved escalated shell execution works. Browser checks use project-local Playwright and isolated headless Chrome, without the user's browser profile.
- Test suite emits one third-party Starlette/httpx deprecation warning; all checks pass.
- Model edits can affect shared styles/layout; runtime selections may require data/template edits. Color locators without stable IDs follow DOM position and may target different content after reordering. SVG slice cropping can partly hide markers; prompts require full map fit and actual data additions.
- Add authentication and deployment controls before exposing the loopback-only services externally.

## Recent decisions
- Output budget grew 16000 -> 32000 after Opus truncation, then 64000 after Haiku. Compact-code guidance and count-only diagnostics supplement the cap; no automatic paid continuation.
- Fable retention permission was enabled once after approval; other models keep normal policies and model selection never rewrites account settings.

## User notes (preserve verbatim)

## Last verified
- 2026-11-12: checked frontend app/color modules, selection/preview/component bridges, runtime, backend edit prompt, tests and root/backend READMEs. Full suite: 141 passed, one existing third-party warning. No AWS requests or credential/routing/retention changes for local colors.
- Rebuilt both Docker services: healthy. Post-prompt generator checks: 26 passed; container color-export smoke check passed.
- Real browser + fake HTTP workflow passed background/text/border/SVG fill/stroke palette changes, isolated targets, live state/cost preservation, Accept/Undo and standalone downloads. Existing AI proposal/accept/undo/failure/Clear flow also passed; 4 fake HTTP requests, zero AWS calls or JS errors. Helper verify_element_editing.py; screenshots/summary: codex_helper/element_editing/.
- Prior live checks remain valid: selected Sonnet button edit preserved unrelated content/handlers; map edit added 3 EPoI, yielding 8 EPoI + 2 stations fully visible/clickable at 720×980 and 720×430. Artifacts: codex_helper/element_editing_live/ and map_addition_live/. Existing results need a new edit to apply revised map guidance.

# Mockup Studio

Describe a website or mobile app, choose a Claude model, and preview/download
the generated HTML/CSS/JavaScript prototype. An independent Streamlit frontend communicates
with a FastAPI backend over HTTP. The backend uses AWS Bedrock to read optional
project documents and generate the mockup.

## Start both services

Keep your existing `aws_credentials.json` at the repository root, then run:

```sh
docker compose up --build
```

- [UI](http://localhost:8501)
- [API documentation](http://localhost:8001/docs)
- [API health](http://localhost:8001/health)

These are the default host ports for Docker Compose. Set `MOCKUP_BACKEND_PORT`
and `MOCKUP_FRONTEND_PORT` in `.env` to customize them.

Use `docker compose up --build -d` to run in the background and
`docker compose down` to stop. Both services run as non-root users. The backend
receives a read-only credential-file mount; credentials are never copied into
either image or sent to the frontend.

## Generate a mockup

1. Choose **Sonnet 5.5** (default), **Opus 5.5**, **Haiku 5.5**, or **Fable 5.2**.
   **Generation effort** offers **App default**, **Adaptive (model default)**,
   **Low**, **Medium**, and **High**.
2. Optionally open **Project documents**, upload up to five PDF, DOCX, or
   UTF-8 TXT files totaling 4 MiB, and choose **Amazon Nova Lite** or
   **Claude Haiku 5.5** as the document reader. Use PDF for scans and diagrams.
   With Haiku, you can also turn on **Extended thinking**. Its reasoning and
   the written brief share the 9,000-token reader output budget.
3. Enter your design brief and click **Generate mockup**. If you uploaded
   files, the chosen reader extracts a project brief first. The mockup model
   uses it alongside your prompt and the Sinergia template.
4. Inspect the **Personalize** or **Mobile** preview, view the HTML source, or download HTML.
5. Check the estimated total and individual reading and generation costs at
   the bottom. The session reuses the last brief when the files, reader, and
   thinking setting match, with zero additional cost for reading.

**Clear everything** clears the prompt, uploads, cached brief, result and cost,
and restores the model and preview defaults.

The result names the model that generated it. The selected model is never
silently substituted. The current result, one edit proposal, and up to ten
previous accepted versions are held only in the Streamlit session. There is no
chat history, database, or application file store. Clear everything removes
this temporary editing state as well.

**Personalize** replaces the former Desktop mode. Drag any preview border or
corner to change its width and height; the dimensions show the actual viewport
in CSS pixels. **Reset size** restores the initial size. You can also focus a
resize handle and use arrow keys (Shift for larger steps). Width stays within
the available column; viewport height can range from 240 to 1,200 pixels, and
the page grows to fit taller previews. **Mobile** is a fixed 390 × 568 preset,
constrained to the available width on narrower screens.

Resizing keeps the generated app running without another API request. Responsive
CSS adapts to the new viewport; fixed-width designs keep their own layout.
Switching presets or generating a new result restores the initial dimensions.
The original source and download are unchanged.

## Edit a mockup

Choose **Edit selected part** for a specific element or **Edit whole mockup**
for general changes. Both model-edit options use the current accepted HTML,
the chosen **Edit model** and **Edit effort**, and the same proposal, cost and
Undo workflow. Suggested improvements also use those edit controls.

### Edit a selected part

1. Choose **Personalize**, **Edit selected part**, and enable **Select and edit**.
2. Click the element to change. It is highlighted without activating its normal
   action. **Select parent** expands the selection to its containing section;
   Escape clears it. Turn selection off to interact with the app normally.
3. Choose an **Edit model**, describe the change, and click **Propose changes**.
4. Inspect the proposed preview and HTML source. **Accept changes** makes it the
   current version. **Undo** discards an unaccepted proposal, or restores a
   previous accepted version (up to ten edits).

An edit sends the full current HTML, a bounded DOM snapshot/locator of the
selection, and the instruction to the selected model. The backend requests a
complete updated document while preserving unrelated content, IDs and behavior.
Shared CSS/layout edits may still affect nearby elements; review the result.
For maps, specify a count when useful (for example, "add three emergency points
with distinct names and clickable details"). Instructions also require updating
the actual data/renderer and fitting existing/new markers within the SVG map;
merely changing labels is insufficient. Older results that crop a map can be
edited to fit its full extent instead of using SVG `slice` sizing.
The model never receives AWS credentials. Selection messages are restricted to
the current preview channel and frame; generated code keeps its opaque sandbox.

Until acceptance, **Download accepted HTML** exports the previous accepted
version while the preview/source show the proposal. Preview selection overlays
and selection/resize helpers are never part of the source or downloads. Editing
is available for API results; configured demo mode continues to make no AWS calls.
Accept, Undo, selection and resizing do not call a model. Failed edits preserve
the accepted result. Applying a version reloads the prototype's demo state.

### Edit the whole mockup

Choose **Edit whole mockup** under **Edit scope**. No element selection is needed.
Choose an **Edit model**, enter an instruction in **Describe your changes**, and
click **Propose changes**. Examples: "use a dark theme throughout," "make all
text easier to read," or "add a Settings screen with working navigation."
This works with both **Personalize** and **Mobile** previews.

The model receives the current accepted HTML and the general instruction, with
guidance to apply the change across relevant screens while preserving unrelated
content and behavior. It is a new model request with the usual estimated cost.
Review the proposed preview/source, then **Accept changes** or **Undo**. Downloads
keep the accepted version until acceptance. Failed requests preserve the current
mockup; retrying is manual. Scope switches do not call a model. Finish any pending
local text/color proposal before switching scope or requesting a model edit.

### Suggested improvements

Each AI generation or edit can return **zero, one or two** optional improvements.
When present, they appear as buttons under **Suggested improvements**, in the
prototype's language. No suggestions are forced when the model has none.
They are generated in the **same model response** as the HTML, without a second
analysis request. Their output tokens are included in the normal cost estimate.

Choose an **Edit model** and click a suggestion to propose that improvement using
the current accepted HTML. This makes one normal whole-mockup edit request with
its usual cost; no element selection is required. Review with **Accept changes**
or **Undo**. This also works in Mobile preview. Suggestions accompanying a pending
proposal are disabled until you accept or undo it, so changes cannot be stacked
over an unreviewed version. Accepted results use their own fresh suggestions;
Undo restores those belonging to the previous version. Failed requests keep
the current mockup and allow a manual retry.

Local text/color editing makes no suggestion request and retires older
suggestions when accepted. Undo restores them with the prior version. Demo
mode shows no model suggestions. Suggestion metadata is kept separate from the
preview, HTML source and downloads; malformed or absent optional metadata leaves
an otherwise valid mockup usable with no suggestions.

### Change colors locally

Select an element in **Personalize** to open **Selected colors** on the left.
Choose an available property (**Background**, **Text**, **Border**, **SVG fill**
or **SVG stroke**), then click a palette color or choose a **Custom color**.
The preview updates immediately, preserving the running app's state. You can
adjust several properties or select another element before accepting.

**Accept local changes** saves the colors; **Undo local preview** discards them.
The existing **Accept changes** and **Undo** controls work too, including Undo
after acceptance. Accept or undo a color preview before requesting a model edit.
Color changes make no backend/model request and leave the latest request cost
unchanged. Downloads include the colors only after acceptance, as scoped color
settings and a small script that reapplies them to dynamically rendered elements.
The prototype's existing scripts and data are preserved.

Only properties supported by the selected element appear. Select an individual
SVG shape to recolor it; photos and canvas pixels are not supported. Background
changes replace gradients/images with a solid color. Transparent colors initially
show a white swatch. Changes target one unique element rather than shared CSS
classes; for elements without stable IDs, the target follows its DOM position
and may move if the prototype reorders its content.

### Change written text locally

In **Personalize**, enable **Select and edit** and click a heading, paragraph,
label, button text, or SVG text. **Selected text** appears on the left. Enter
the **Replacement text** and click **Preview text**. **Accept local changes**
saves the proposal; **Undo local preview** discards it. You can stage text and
color changes together, including several selected elements, before accepting.

Text changes are plain text: `<b>hello</b>` displays literally. Existing child
icons, formatting, spacing and click handlers are preserved. If an element has
several direct text segments, choose a **Text segment**; for nested labels, click
the text element itself. Form field values, placeholders, CSS-generated text,
and words drawn into photos/canvas require a model edit instead.

Edits update the running preview without another model request or added cost.
Accepted HTML contains scoped text settings and a small script so dynamically
recreated elements retain their edited labels. Targets without stable IDs follow
DOM position; text segments follow their position among an element's child nodes.
Review changes if the prototype reorders its content. Acceptance, downloads and
the ten-version Undo history work the same way as for colors. Clear everything
removes text proposals and resets the cost display as well.

Claude returns text, so this project requests complete, self-contained HTML/CSS/JavaScript
documents. Visual maps, icons, and illustrations can use inline SVG/CSS and
embedded image data. Inline JavaScript runs in an isolated preview: buttons,
toggles, filters, marker details, forms, and screen navigation can work with
sample data held in memory. A location button simulates choosing a demo
territory. Real geolocation, remote assets, external map services, and live data
requests remain unavailable. The HTML download contains the accepted document,
including accepted local text/color settings, so inspect it before opening untrusted
output outside the sandbox.

The generated app runs in a nested iframe with scripts and local form handling
enabled, without same-origin access to Streamlit, storage, popups, or parent
navigation. Content Security Policy blocks network requests, external scripts,
and navigation to remote pages. In-page links remain local, and fragment
attributes are preserved for JavaScript navigation. Preview adjustments do not
change the source view or downloaded HTML. Intentional accepted edits do.

Regenerate older mockups to get the new interactive behavior. Enabling scripts
does not add event handlers to controls that were generated as static decoration.
Model-generated behavior can still need refinement through a more specific brief.

The UI has no sidebar or generation-mode selector. Backend API generation is
the default. To run a fixed example without AWS charges, set `UI_MODE=demo` in
the frontend environment and restart it. The model selector is disabled in
that configured demo mode, which is clearly labelled and does not generate
from your prompt.

## Cost estimates

Each generation or edit request shows its estimated inference cost in USD, based on
the input/output token counts reported by AWS and the selected model's standard
rates. Output usage already includes reasoning tokens. **Cost breakdown** shows
the input and output portions. A new request replaces the previous estimate;
it is not a running session total. Accept and Undo keep the latest request cost
visible and do not reverse AWS charges. A failed request with unknown usage
shows Unavailable, while local validation does not replace the previous cost.
Clearing removes the displayed estimate and
does not change AWS usage that has already been billed. The configured mode is
preserved when clearing, while the model resets to Sonnet and preview to Personalize.

Rates are maintained in `backend/pricing.py`, checked on 2026-11-11 against
[published model pricing](https://platform.claude.com/docs/en/about-claude/pricing)
and [AWS Bedrock pricing](https://aws.amazon.com/bedrock/pricing/). Geographic
inference profiles include the documented 10% premium over global routing.
Taxes, negotiated discounts, hosting, and unsuccessful requests are excluded;
the displayed estimate is not an AWS invoice. Missing or unsupported usage is
shown as **Unavailable**, not as a free generation. Demo mode shows zero cost.

## AWS model access

Sonnet, Opus, and Haiku use EU inference profiles with the existing Frankfurt
configuration. Fable uses global routing and requires AWS review with up to
30-day retention. The UI shows that distinction before submission.

Live checks on 2026-11-11 generated HTML successfully with all four models.
Fable's required `aws_review` opt-in was enabled once in Frankfurt with the
user's approval, and a real Fable generation succeeded afterward. The dropdown
only chooses a model; it does not toggle the regional account policy.

AWS applies data handling per model. Fable requires retention for up to 30 days
and potential AWS review; Sonnet, Opus, and Haiku retain their normal model
policies. Enabling the account permission does not force every model's traffic
to be retained. See [AWS retention controls](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html).

If AWS reports a model is temporarily unavailable (HTTP 503), wait and retry
manually, or select another model. AWS describes this as a transient capacity
error; model activation may still be valid. See
[AWS error guidance](https://docs.aws.amazon.com/bedrock/latest/userguide/troubleshooting-api-error-codes.html).

See [backend/README.md](backend/README.md) for model IDs, access prerequisites,
API contracts, errors, and optional per-model region/profile overrides.

## Configuration

Optionally copy `.env.example` to `.env`. Docker Compose reads it automatically.

| Setting | Default |
| --- | --- |
| `UI_MODE` | `api` |
| `MOCKUP_BACKEND_PORT` | `8001` |
| `MOCKUP_FRONTEND_PORT` | `8501` |
| `BACKEND_URL` in Docker | `http://backend:8000` |
| `BACKEND_TIMEOUT_SECONDS` | `330` |
| `BEDROCK_TIMEOUT_SECONDS` | `300` |
| `BEDROCK_MAX_TOKENS` | `64000` |
| `BEDROCK_EFFORT` | `medium` |

High-effort generation and edits give Bedrock at least 600 seconds to return a
response. The frontend allows at least 630 seconds for requests whose effort
selection can resolve to High. If you configure a Bedrock timeout above 600
seconds, set the frontend timeout above it.

The AWS region defaults to the credential file's region. Explicit `AWS_REGION`
or per-model overrides can be set in `.env`. Run `docker compose up -d --build`
after configuration or code changes. If you previously created `.env` with
`UI_MODE=demo`, change it to `api` to use real generation.

The token budget covers reasoning and generated HTML together. The default is
64,000 after detailed Opus and Haiku requests reached earlier limits. If your
existing `.env` sets `BEDROCK_MAX_TOKENS=16000` or `32000`, change it to `64000`
and recreate the backend. The larger allowance reduces truncation; it does not
guarantee every brief will fit. Charges depend on tokens actually generated.

## Run with Python

Python 3.10 or newer, from the repository root:

```sh
python -m venv .venv
```

Activate with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell, or
`source .venv/bin/activate` on macOS/Linux. Install and start the backend:

```sh
python -m pip install -r backend/requirements.txt -r frontend/requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

In another activated terminal, from the same repository root:

```sh
python -m streamlit run frontend/app.py
```

The frontend defaults to `http://localhost:8000` outside Docker. Python runs
read terminal environment variables, not `.env` files. For example, in PowerShell:

```powershell
$env:BACKEND_URL = "http://localhost:8000"
$env:UI_MODE = "api"
python -m streamlit run frontend/app.py
```

Docker loads the frontend theme automatically. Optional local theme flags:

```sh
python -m streamlit run frontend/app.py --theme.base=light --theme.primaryColor="#2D5B4D" --theme.backgroundColor="#F7F8F5" --theme.secondaryBackgroundColor="#EDF0E9" --theme.textColor="#202C27" --browser.gatherUsageStats=false
```

## Checks

Validate the Docker Compose configuration from the repository root:

```sh
docker compose config --quiet
```

If you have local copies of `requirements-dev.txt`, `backend/tests/` and
`frontend/tests/`, run the Python checks with:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest backend/tests frontend/tests -q
```

Automated tests use fake AWS credentials and simulated model responses. They
do not incur inference charges. Live generation occurs only when a prompt is
submitted in API mode or an explicit API generation request is made.

Browser regression tests use an isolated headless Chromium session and never
open a user browser profile. Set `PREVIEW_BROWSER_EXECUTABLE` to an installed
Chrome/Chromium/Edge executable if it is not detected. Those tests are skipped
when no supported browser is installed.

# Sinergia-style Bootstrap 5 Template

A reusable, backend-free UI starter for internal web applications that share one visual identity: dark navy sidebar, red active item, dark-to-red page header, white rounded cards on a light background.

The design was extracted by eye from a reference screenshot. **All colours, radii and sizes are approximations, not official brand values.** The template contains no logo or proprietary assets; the sidebar shows a text placeholder for the application name.

* HTML5 · Bootstrap 5.3.3 · Bootstrap Icons 1.11.3 · plain CSS · vanilla JavaScript
* No build step, no framework, no backend. Open `index.html` in a browser (an internet connection is needed for the CDN files).

---

## 1. Folder structure

```text
sinergia-bootstrap-template/
├── index.html      Example page: layout + every reusable component
├── css/
│   └── styles.css  Design tokens (CSS variables) + component styles
├── js/
│   └── app.js      Sidebar, navigation state, tooltips, form helpers
└── README.md
```

## 2. Quick start

1. Copy the folder into your project (or copy `css/styles.css` and `js/app.js` into your existing asset folders).
2. Open `index.html` in a browser.
3. Edit the application name, the sidebar items and the page content as described below.
4. For another page, copy `index.html` (see [Adding a page](#6-adding-a-new-page)).

**CDN files.** `index.html` loads Bootstrap CSS/JS and Bootstrap Icons from jsDelivr with pinned versions and SRI hashes. For offline or intranet use, download the same versions, put them in a `vendor/` folder and change the three `<link>`/`<script>` URLs (and remove the `integrity`/`crossorigin` attributes, or recompute the hashes).

**Web font.** The three Google Fonts lines in `<head>` are optional. Remove them and the font falls back to the system UI font (`--sg-font-family`).

## 3. Changing the application name

Edit **one** line in `<head>`:

```html
<meta name="application-name" content="Invoice Manager">
```

`app.js` copies that value into every element marked `data-app-name` (sidebar brand, mobile top bar, footer) and into the `<title>` (the part after the last ` · `). The same text is also present in the HTML as a fallback, so the page reads correctly without JavaScript — update it too if you care about the no-JS case.

Page title and subtitle live in the page header block:

```html
<header class="page-header">
  <div class="page-header__content">
    <h1 class="page-header__title">Your page title</h1>
    <p class="page-header__subtitle">Your subtitle</p>
  </div>
</header>
```

The breadcrumb (`<nav aria-label="Breadcrumb">`), the eyebrow pill (`.page-header__eyebrow`) and the actions (`.page-header__actions`) are optional — delete any of them.

## 4. Sidebar: add, remove, reorder

All navigation lives in `<aside id="appSidebar">`, in a plain `<ul>`. The number of items is unlimited (the list scrolls), and long labels wrap. Reorder items by moving their `<li>`.

**Link**

```html
<li>
  <a class="sidebar-link" href="customers.html">
    <i class="bi bi-people sidebar-link__icon" aria-hidden="true"></i>
    <span class="sidebar-link__label">Customers</span>
  </a>
</li>
```

Pick any icon name from <https://icons.getbootstrap.com> and use it as `bi bi-<name>`.

**Group with sub-menu** (the `id` in `data-bs-target`, `aria-controls` and the `<ul>` must match and be unique)

```html
<li>
  <button class="sidebar-link" type="button" data-bs-toggle="collapse"
          data-bs-target="#nav-billing" aria-expanded="false" aria-controls="nav-billing">
    <i class="bi bi-receipt sidebar-link__icon" aria-hidden="true"></i>
    <span class="sidebar-link__label">Billing</span>
    <i class="bi bi-chevron-down sidebar-link__chevron" aria-hidden="true"></i>
  </button>
  <ul class="sidebar-submenu collapse" id="nav-billing">
    <li><a class="sidebar-sublink" href="invoices.html">Invoices</a></li>
    <li><a class="sidebar-sublink" href="payments.html">Payments</a></li>
  </ul>
</li>
```

**Section label**

```html
<li class="sidebar-section-label" role="presentation">Administration</li>
```

**Active item.** `app.js` compares each link's file name with the current page (`invoices.html` → that link gets the red pill, and its group opens). You can also hard-code it in the HTML for server-rendered pages:

```html
<a class="sidebar-link active" href="index.html" aria-current="page">…</a>
```

Links whose `href` starts with `#` are treated as placeholders: clicking one only moves the highlight and fires a `sg:navigate` event on `document`.

**Footer.** The user chip at the bottom (`.sidebar-footer`) is optional; delete it if unneeded.

### Sidebar behaviour

| Screen | Behaviour |
| --- | --- |
| Desktop (≥ 992 px) | Expanded by default. The top-left button collapses it to an icon-only rail (tooltips show the labels). The choice is remembered in `localStorage` (key `sg.sidebar.collapsed`). Clicking a group while collapsed expands the sidebar first. |
| Tablet / mobile (< 992 px) | Sidebar is an off-canvas drawer opened from the top bar. It closes with the ✕ button, the backdrop, the `Esc` key, or after choosing a link. Page scroll is locked while it is open. |

The breakpoint is defined once in CSS (`@media (min-width: 992px)`) and once in `app.js` (`DESKTOP_QUERY`). Change both together if you ever need a different value.

## 5. Customising colours, radii and sizes

Everything is driven by CSS variables at the top of `css/styles.css` (section 1). Override them in that block, or in a small project stylesheet loaded after it:

```css
:root {
  --sg-primary: #0b6e4f;          /* accent: active menu item, primary buttons */
  --sg-primary-hover: #095a41;
  --sg-primary-active: #074832;
  --sg-primary-rgb: 11, 110, 79;  /* same colour as R, G, B (used for shadows/focus rings) */
  --sg-primary-soft: #e3f4ed;
  --sg-primary-strong: #064632;
  --sg-header-to: #0b4f3a;        /* right-hand end of the page-header gradient */
  --sg-sidebar-width: 15rem;
}
```

| Token | Controls |
| --- | --- |
| `--sg-primary*` | Active nav pill, primary buttons, focus rings, tabs, links, progress bars |
| `--sg-sidebar-from` / `--sg-sidebar-to` | Sidebar background gradient |
| `--sg-header-from` / `--sg-header-via` / `--sg-header-to` | Page header gradient |
| `--sg-bg-from` / `--sg-bg-to` | Page background gradient (light area) |
| `--sg-ink`, `--sg-text`, `--sg-muted` | Headings / dark buttons, body text, secondary text |
| `--sg-border`, `--sg-border-strong` | Card hairlines, input borders |
| `--sg-success*`, `--sg-danger*`, `--sg-warning*`, `--sg-info*` | Status colours (text, soft background, chart fill) |
| `--sg-radius-sm` … `--sg-radius-xl` | Inputs/buttons → nested cards → cards → page header/modals |
| `--sg-sidebar-width`, `--sg-sidebar-width-collapsed`, `--sg-content-max`, `--sg-gap` | Layout dimensions and spacing between page sections |
| `--sg-font-family`, `--sg-font-size-*` | Typography |

Bootstrap's own theme variables (`--bs-primary`, `--bs-success`, …) are re-pointed at these tokens in section 2, so Bootstrap utilities such as `.text-primary`, `.bg-success-subtle` or `.border-danger` follow the theme automatically.

## 6. Adding a new page

Copy `index.html` and keep everything except the content inside `.app-content__inner`. A minimal page:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="application-name" content="Application Name">
  <title>Customers · Application Name</title>
  <!-- same <link> tags as index.html (Bootstrap, Icons, css/styles.css) -->
</head>
<body>
  <a class="skip-link" href="#main">Skip to main content</a>
  <div class="app-shell">

    <aside class="app-sidebar" id="appSidebar" aria-label="Application sidebar">
      <!-- copy the whole sidebar from index.html -->
    </aside>
    <div class="sidebar-backdrop" data-sidebar-backdrop></div>

    <div class="app-main">
      <header class="app-topbar d-lg-none"><!-- copy from index.html --></header>

      <main class="app-content" id="main" tabindex="-1">
        <div class="app-content__inner">

          <header class="page-header">
            <div class="page-header__content">
              <h1 class="page-header__title">Customers</h1>
              <p class="page-header__subtitle">Manage your customer list.</p>
            </div>
          </header>

          <section class="card">
            <div class="card-header"><h2 class="panel-title"><i class="bi bi-people"></i>Customer list</h2></div>
            <div class="card-body">…your content…</div>
          </section>

        </div>
      </main>
      <footer class="app-footer">…</footer>
    </div>
  </div>
  <script src=".../bootstrap.bundle.min.js"></script>
  <script src="js/app.js"></script>
</body>
</html>
```

If you use a server-side layout (Razor, Blade, Thymeleaf, Django, Twig, …), put the sidebar, top bar and footer in the shared layout and render only the `.app-content__inner` content per page.

## 7. Component cheat sheet

All components use standard Bootstrap classes, extended by a few `sg`-specific ones. `index.html` shows every one in context (see the "Component library" section — delete it in real apps).

| Component | Markup |
| --- | --- |
| Page header | `.page-header` › `.page-header__content` (`__eyebrow`, `__title`, `__subtitle`), `.page-header__actions` |
| Card / panel | Bootstrap `.card` › `.card-header` (`.panel-title` with a `bi` icon) › `.card-body` › `.card-footer` |
| Section heading between cards | `.section-title` (+ `.section-description`) |
| Filter panel | `.card.filter-panel` with a `row g-3 align-items-end` form |
| KPI card | `.card.kpi-card.tone-{neutral\|info\|success\|danger\|warning\|primary}` › `.kpi-card__label`, `__value`, `__meta`, `__icon`; add `.kpi-card--soft` inside another card |
| Buttons | `.btn-primary` (red), `.btn-dark` (navy, main panel action), `.btn-secondary`, `.btn-danger`, `.btn-success`, `.btn-outline-*`, `.btn-ghost`, `.btn-icon` |
| Forms | Bootstrap `.form-label`, `.form-control`, `.form-select`, `.form-check`, `.input-group`; validation with `.needs-validation` |
| Table | `.table-responsive` › `.table.table-sg.table-hover`; `.col-numeric`, `.col-actions` helpers |
| Badges | `.badge.badge-soft-{primary\|success\|danger\|warning\|info\|neutral}` (+ `.badge-dot`) |
| Alerts, tabs, pills, dropdowns, modals, pagination, progress, tooltips | Standard Bootstrap markup, restyled |
| Donut chart (CSS only) | `.donut` with `style="--donut-value: 82"` + `.donut__center`, `.chart-legend` |
| Bar chart (CSS only) | `.bar-chart` › `.bar-chart__item` with `style="--value: 60"` |
| Chart placeholder | `.chart-placeholder` — mount Chart.js / ECharts / etc. inside |
| Layout helpers | `.stack` / `.stack-sm` (vertical rhythm), `.meta-list`, `.avatar`, `.text-ink`, `.fs-xs` |

## 8. Reusing the template across applications

The visual identity (CSS + shell markup) is separate from the content. To build two different applications:

**Application 1 — "Order Desk"**

* `application-name`: `Order Desk`
* Sidebar: Dashboard · Orders (group: New, Shipped, Returns) · Customers · Stock · Settings
* Pages: `index.html` (KPI cards for open orders and revenue, bar chart), `orders.html` (filter panel + large `table-sg`), `customers.html` (table + modal form)

**Application 2 — "Field Maintenance"**

* `application-name`: `Field Maintenance`
* Sidebar: Home · Work Orders · Technicians · Map · Reports · Audit Log
* Pages: `index.html` (KPI cards for open jobs and SLA breaches, donut per site), `work-orders.html` (tabs + cards), `technicians.html` (cards grid + form)

Both reuse **the same** `styles.css` and `app.js` untouched. Per project you only change: the `<meta name="application-name">`, the sidebar `<li>` items and icons, the content inside `.app-content__inner`, and optionally a few `--sg-*` tokens. Maintain one copy of `styles.css`/`app.js` (for example in a shared Git repository or an internal npm/NuGet/Composer package) and copy or reference it from each project; put project-specific CSS in a separate file loaded after `styles.css` rather than editing it.

## 9. Accessibility and browser notes

* Semantic landmarks (`aside`, `nav`, `main`, `header`, `footer`), a skip link, `aria-current="page"` on the active item, `aria-expanded` on toggles and groups, visible focus outlines, and `prefers-reduced-motion` support.
* The closed mobile drawer is `visibility: hidden`, so its links are not reachable by keyboard.
* Tested layout targets: current Chrome, Edge, Firefox and Safari. CSS-only charts rely on `conic-gradient` and `aspect-ratio` (all current browsers).
* `localStorage` may be unavailable (private mode, some `file://` contexts); the sidebar then simply starts expanded on every load.
* Charts in this template are simple, static, CSS-only visuals. Use a charting library for interactive or data-driven charts and mount it in `.chart-placeholder`.

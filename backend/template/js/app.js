/* ==========================================================================
   Sinergia-style Bootstrap template — app.js
   --------------------------------------------------------------------------
   Vanilla JS, no dependencies other than Bootstrap's bundle (loaded first).

   Features
     1. Sidebar: desktop collapse (remembered), mobile drawer, backdrop, Esc
     2. Navigation state: active item from the current file name or on click,
        auto-open of the group that contains the active sub-item
     3. Tooltips on sidebar icons while the sidebar is collapsed
     4. Application name injected from <meta name="application-name">
     5. Bootstrap form validation helper and demo-form handling
     6. Generic Bootstrap tooltip initialisation

   Public hook: the document emits a "sg:navigate" CustomEvent when a
   placeholder link (href="#...") is activated, e.g.
     document.addEventListener('sg:navigate', e => console.log(e.detail.href));
   ========================================================================== */
(function () {
  'use strict';

  var STORAGE_KEY = 'sg.sidebar.collapsed';
  var DESKTOP_QUERY = window.matchMedia('(min-width: 992px)'); // keep in sync with the CSS (Bootstrap "lg")
  var root = document.documentElement;
  var hasBootstrap = typeof window.bootstrap !== 'undefined';

  /* ------------------------------------------------------------------------
     Small helpers
     ------------------------------------------------------------------------ */
  function readCollapsedPreference() {
    try { return window.localStorage.getItem(STORAGE_KEY) === '1'; }
    catch (err) { return false; }          // storage can be blocked (private mode, file://)
  }

  function writeCollapsedPreference(value) {
    try { window.localStorage.setItem(STORAGE_KEY, value ? '1' : '0'); }
    catch (err) { /* ignore */ }
  }

  function isDesktop() { return DESKTOP_QUERY.matches; }

  /* ------------------------------------------------------------------------
     4. Application name  (runs even on pages without a sidebar)
     ------------------------------------------------------------------------ */
  function applyApplicationName() {
    var meta = document.querySelector('meta[name="application-name"]');
    var name = meta && meta.getAttribute('content');
    if (!name) return;

    document.querySelectorAll('[data-app-name]').forEach(function (el) {
      el.textContent = name;
    });

    // "Page · Application" document title: replace the part after the last " · "
    var parts = document.title.split(' · ');
    document.title = parts.length > 1 ? parts.slice(0, -1).join(' · ') + ' · ' + name : document.title;
  }

  function applyYear() {
    document.querySelectorAll('[data-year]').forEach(function (el) {
      el.textContent = String(new Date().getFullYear());
    });
  }

  /* ------------------------------------------------------------------------
     5. Forms
     ------------------------------------------------------------------------ */
  function initForms() {
    // Bootstrap-style validation: add class "needs-validation" + "novalidate" to a form.
    document.querySelectorAll('form.needs-validation').forEach(function (form) {
      form.addEventListener('submit', function (event) {
        if (!form.checkValidity()) {
          event.preventDefault();
          event.stopPropagation();
        }
        form.classList.add('was-validated');
      });
      form.addEventListener('reset', function () { form.classList.remove('was-validated'); });
    });

    // Demo forms never navigate away. Remove the data-demo attribute in real apps.
    document.querySelectorAll('form[data-demo]').forEach(function (form) {
      form.addEventListener('submit', function (event) { event.preventDefault(); });
    });
  }

  /* ------------------------------------------------------------------------
     6. Generic tooltips
     ------------------------------------------------------------------------ */
  function initTooltips() {
    if (!hasBootstrap) return;
    document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(function (el) {
      window.bootstrap.Tooltip.getOrCreateInstance(el);
    });
  }

  /* ------------------------------------------------------------------------
     1-3. Sidebar
     ------------------------------------------------------------------------ */
  function initSidebar() {
    var sidebar = document.getElementById('appSidebar');
    if (!sidebar) return;

    var toggles = Array.prototype.slice.call(document.querySelectorAll('[data-sidebar-toggle]'));
    var backdrop = document.querySelector('[data-sidebar-backdrop]');
    var navLinks = Array.prototype.slice.call(sidebar.querySelectorAll('a.sidebar-link, a.sidebar-sublink'));
    var tooltipTargets = Array.prototype.slice.call(sidebar.querySelectorAll('.sidebar-link'));
    var tooltips = [];

    function isCollapsed() { return root.classList.contains('sidebar-collapsed'); }
    function isOpen() { return root.classList.contains('sidebar-open'); }

    /* --- Tooltips shown only when the desktop sidebar is collapsed ---------- */
    function buildTooltips() {
      if (!hasBootstrap) return;
      tooltips = tooltipTargets.map(function (el) {
        var label = el.querySelector('.sidebar-link__label');
        return window.bootstrap.Tooltip.getOrCreateInstance(el, {
          title: label ? label.textContent.trim() : '',
          placement: 'right',
          container: 'body',
          trigger: 'hover focus'
        });
      });
    }

    function syncTooltips() {
      var active = isDesktop() && isCollapsed();
      tooltips.forEach(function (tip) {
        if (active) { tip.enable(); } else { tip.hide(); tip.disable(); }
      });
    }

    /* --- Toggle buttons: aria state + accessible names ----------------------- */
    function syncToggleButtons() {
      var expanded = isDesktop() ? !isCollapsed() : isOpen();
      var label = isDesktop()
        ? (isCollapsed() ? 'Expand sidebar' : 'Collapse sidebar')
        : (isOpen() ? 'Close navigation' : 'Open navigation');

      toggles.forEach(function (btn) {
        btn.setAttribute('aria-expanded', String(expanded));
        btn.setAttribute('aria-label', label);
      });
      syncTooltips();
    }

    /* --- Desktop: collapse / expand ------------------------------------------ */
    function setCollapsed(collapsed, remember) {
      root.classList.toggle('sidebar-collapsed', collapsed);
      if (remember) writeCollapsedPreference(collapsed);
      syncToggleButtons();
    }

    /* --- Mobile / tablet: drawer ----------------------------------------------- */
    function openDrawer() {
      root.classList.add('sidebar-open');
      syncToggleButtons();
      var closeBtn = sidebar.querySelector('[data-sidebar-toggle]');
      if (closeBtn) window.requestAnimationFrame(function () { closeBtn.focus(); });
    }

    function closeDrawer(returnFocus) {
      if (!isOpen()) return;
      root.classList.remove('sidebar-open');
      syncToggleButtons();
      if (returnFocus) {
        var opener = toggles.filter(function (btn) { return !sidebar.contains(btn); })[0];
        if (opener) opener.focus();
      }
    }

    function toggleSidebar() {
      if (isDesktop()) {
        setCollapsed(!isCollapsed(), true);
      } else if (isOpen()) {
        closeDrawer(true);
      } else {
        openDrawer();
      }
    }

    toggles.forEach(function (btn) { btn.addEventListener('click', toggleSidebar); });
    if (backdrop) backdrop.addEventListener('click', function () { closeDrawer(true); });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !isDesktop() && isOpen()) closeDrawer(true);
    });

    // Crossing the breakpoint: always leave the drawer closed
    var onBreakpointChange = function () {
      root.classList.remove('sidebar-open');
      syncToggleButtons();
    };
    if (DESKTOP_QUERY.addEventListener) { DESKTOP_QUERY.addEventListener('change', onBreakpointChange); }
    else if (DESKTOP_QUERY.addListener) { DESKTOP_QUERY.addListener(onBreakpointChange); } // old Safari

    /* --- 2. Navigation state ------------------------------------------------------ */
    function clearActive() {
      sidebar.querySelectorAll('.active, [aria-current]').forEach(function (el) {
        el.classList.remove('active');
        el.removeAttribute('aria-current');
      });
      sidebar.querySelectorAll('.is-parent-active').forEach(function (el) {
        el.classList.remove('is-parent-active');
      });
    }

    function setActive(link, silent) {
      clearActive();
      link.classList.add('active');
      link.setAttribute('aria-current', 'page');

      // Sub-item: highlight and open its group
      var submenu = link.closest('.sidebar-submenu');
      if (submenu) {
        var trigger = sidebar.querySelector('[data-bs-target="#' + submenu.id + '"]');
        if (trigger) {
          trigger.classList.add('is-parent-active');
          trigger.setAttribute('aria-expanded', 'true');
        }
        submenu.classList.add('show');
      }

      if (!silent) {
        document.dispatchEvent(new CustomEvent('sg:navigate', {
          detail: { link: link, href: link.getAttribute('href') }
        }));
      }
    }

    function currentFileName() {
      var last = window.location.pathname.split('/').pop();
      return last ? decodeURIComponent(last) : 'index.html';
    }

    function linkFileName(link) {
      var href = link.getAttribute('href') || '';
      if (!href || href.charAt(0) === '#' || /^[a-z][a-z0-9+.-]*:/i.test(href)) return null;
      return href.split(/[?#]/)[0].split('/').pop() || 'index.html';
    }

    function markActiveFromLocation() {
      var page = currentFileName();
      var match = navLinks.filter(function (link) { return linkFileName(link) === page; })[0];
      if (match) {
        setActive(match, true);
        return;
      }
      // Fall back to whatever the HTML already marks as active (also opens its group)
      var preset = sidebar.querySelector('a.active, a[aria-current="page"]');
      if (preset) setActive(preset, true);
    }

    // Placeholder links (href="#...") update the active state without navigating.
    // Links to real pages are left alone: the next page marks itself on load.
    // Collapsed desktop sidebar: a group button first expands the sidebar and opens the group.
    // Bootstrap registers its data-api click handler in the capture phase on `document`,
    // so this listener must sit one level higher (capture phase on `window`) to run first.
    window.addEventListener('click', function (event) {
      var groupToggle = event.target.closest && event.target.closest('#appSidebar [data-bs-toggle="collapse"]');
      if (!groupToggle || !isDesktop() || !isCollapsed()) return;

      event.preventDefault();
      event.stopPropagation();        // keeps Bootstrap from toggling the group a second time
      setCollapsed(false, true);
      var target = document.querySelector(groupToggle.getAttribute('data-bs-target'));
      if (target && hasBootstrap) window.bootstrap.Collapse.getOrCreateInstance(target, { toggle: false }).show();
    }, true);

    sidebar.addEventListener('click', function (event) {
      var link = event.target.closest('a.sidebar-link, a.sidebar-sublink');
      if (!link) return;

      var href = link.getAttribute('href') || '';
      if (href.charAt(0) === '#') {
        if (href === '#') event.preventDefault();
        setActive(link, false);
      }
      if (!isDesktop()) closeDrawer(false);
    });

    /* --- Init ---------------------------------------------------------------------- */
    if (readCollapsedPreference()) root.classList.add('sidebar-collapsed');
    buildTooltips();
    markActiveFromLocation();
    syncToggleButtons();

    // Enable CSS transitions only after the first paint (avoids animating the restored state)
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () { root.classList.add('sg-ready'); });
    });
  }

  /* ------------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------------ */
  applyApplicationName();
  applyYear();
  initForms();
  initTooltips();
  initSidebar();
})();

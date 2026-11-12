// Preview-only instrumentation. Never included in model source or downloads.
(() => {
  const channel = '__EDITOR_CHANNEL__';
  let enabled = false, selected = null, hovered = null, overlay = null;
  const ignored = new Set(['html', 'body', 'head', 'script', 'style', 'meta', 'link', 'title']);
  const usable = element => element instanceof Element && !ignored.has(element.localName) &&
    !element.closest('[data-mockup-editor]');

  function highlight(element) {
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.dataset.mockupEditor = 'overlay';
      overlay.setAttribute('aria-hidden', 'true');
      Object.assign(overlay.style, { position: 'fixed', pointerEvents: 'none', zIndex: '2147483647',
        border: '2px solid #16815f', background: '#16815f12', boxSizing: 'border-box' });
      document.documentElement.appendChild(overlay);
    }
    if (!enabled || !element || !element.isConnected) { overlay.hidden = true; return; }
    const bounds = element.getBoundingClientRect();
    overlay.hidden = false;
    Object.assign(overlay.style, { left: `${bounds.left}px`, top: `${bounds.top}px`,
      width: `${bounds.width}px`, height: `${bounds.height}px`,
      borderStyle: element === selected ? 'solid' : 'dashed' });
  }

  function selectorFor(element) {
    const parts = [];
    for (let node = element; node && node !== document.body; node = node.parentElement) {
      if (node.id && document.querySelectorAll(`#${CSS.escape(node.id)}`).length === 1) {
        parts.unshift(`#${CSS.escape(node.id)}`); break;
      }
      const siblings = node.parentElement ? [...node.parentElement.children].filter(s => s.localName === node.localName) : [node];
      parts.unshift(`${CSS.escape(node.localName)}:nth-of-type(${siblings.indexOf(node) + 1})`);
    }
    return parts.join(' > ');
  }

  function select(element) {
    if (!usable(element)) return;
    const selector = selectorFor(element);
    if (!selector || selector.length > 2000) return;
    selected = element;
    hovered = null;
    highlight(selected);
    const clone = element.cloneNode(true);
    clone.querySelectorAll('[data-mockup-editor]').forEach(node => node.remove());
    parent.postMessage({ type: 'mockup-selection', channel, selection: {
      selector, tag: element.localName.slice(0, 80),
      text: (element.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 500),
      html: clone.outerHTML.slice(0, 16000),
    } }, '*');
  }

  window.addEventListener('message', event => {
    const packet = event.data;
    if (event.source !== parent || !packet || packet.channel !== channel) return;
    if (packet.type === 'mockup-select-mode' && typeof packet.enabled === 'boolean') {
      enabled = packet.enabled;
      highlight(selected);
    } else if (packet.type === 'mockup-select-parent' && enabled && selected) {
      select(selected.parentElement);
    }
  });
  document.addEventListener('pointerover', event => {
    if (!enabled || !usable(event.target)) return;
    hovered = event.target;
    highlight(hovered);
  }, true);
  document.addEventListener('pointerout', () => { if (enabled) highlight(selected); }, true);
  ['pointerdown', 'pointerup', 'mousedown', 'mouseup'].forEach(type => {
    document.addEventListener(type, event => { if (enabled) event.stopImmediatePropagation(); }, true);
  });
  document.addEventListener('click', event => {
    if (!enabled) return;
    event.preventDefault(); event.stopImmediatePropagation();
    select(event.target);
  }, true);
  document.addEventListener('keydown', event => {
    if (!enabled || event.key !== 'Escape') return;
    event.preventDefault(); event.stopImmediatePropagation();
    selected = null; hovered = null; highlight(null);
    parent.postMessage({ type: 'mockup-selection', channel, selection: null }, '*');
  }, true);
  document.addEventListener('scroll', () => highlight(hovered || selected), true);
  window.addEventListener('resize', () => highlight(hovered || selected));
})();

// Preview-only instrumentation. Never included in model source or downloads.
(() => {
  const channel = '__EDITOR_CHANNEL__';
  let enabled = false, selected = null, hovered = null, overlay = null;
  const ignored = new Set(['html', 'body', 'head', 'script', 'style', 'meta', 'link', 'title']);
  const usable = element => element instanceof Element && !ignored.has(element.localName) &&
    !element.closest('[data-mockup-editor]');

  function textNodesFor(element) {
    if (['script', 'style', 'template', 'noscript', 'textarea', 'input', 'select', 'option'].includes(element.localName)) return [];
    const nodes = [];
    [...element.childNodes].forEach((node, index) => {
      if (node.nodeType !== Node.TEXT_NODE || index > 2000 || node.data.length > 4000) return;
      if (node.data.trim() || node.data === '') nodes.push({index, text: node.data.trim()});
    });
    return nodes.length <= 20 ? nodes : [];
  }

  function colorsFor(element) {
    const style = getComputedStyle(element), colors = {};
    const canvas = document.createElement('canvas'); canvas.width = canvas.height = 1;
    const context = canvas.getContext('2d', {willReadFrequently: true});
    const hex = value => {
      context.clearRect(0, 0, 1, 1);
      context.fillStyle = value === 'currentcolor' ? style.color : value;
      context.fillRect(0, 0, 1, 1);
      const rgba = context.getImageData(0, 0, 1, 1).data;
      return rgba[3] === 0 ? '#FFFFFF' : '#' + [...rgba].slice(0, 3).map(v => v.toString(16).padStart(2, '0')).join('').toUpperCase();
    };
    if (element instanceof SVGElement) {
      const painted = new Set(['path', 'rect', 'circle', 'ellipse', 'polygon', 'polyline', 'line', 'text', 'tspan', 'use']);
      if (painted.has(element.localName)) {
        if (style.fill !== 'none' && Number(style.fillOpacity) > 0 && !/rgba\([^)]*,\s*0\s*\)/.test(style.fill)) colors.fill = hex(style.fill);
        if (style.stroke !== 'none' && parseFloat(style.strokeWidth) > 0 && Number(style.strokeOpacity) > 0) colors.stroke = hex(style.stroke);
      }
    } else if (element instanceof HTMLElement) {
      const media = new Set(['img', 'video', 'audio', 'canvas', 'iframe', 'object', 'embed', 'br', 'hr']);
      const nativeControl = element.localName === 'input' && ['checkbox', 'radio', 'color', 'range', 'file', 'hidden'].includes(element.type);
      if (!media.has(element.localName) && !nativeControl) colors['background-color'] = hex(style.backgroundColor);
      const directText = [...element.childNodes].some(node => node.nodeType === Node.TEXT_NODE && node.textContent.trim());
      if (directText || ['textarea', 'select'].includes(element.localName) ||
          (element.localName === 'input' && !['checkbox', 'radio', 'color', 'range', 'file', 'hidden'].includes(element.type))) colors.color = hex(style.color);
      for (const side of ['Top', 'Right', 'Bottom', 'Left']) {
        if (!['none', 'hidden'].includes(style[`border${side}Style`]) && parseFloat(style[`border${side}Width`]) > 0) {
          colors['border-color'] = hex(style[`border${side}Color`]); break;
        }
      }
    }
    return colors;
  }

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
      if (/^[A-Za-z_][\w-]*$/.test(node.id) && document.querySelectorAll(`#${CSS.escape(node.id)}`).length === 1) {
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
    }, colors: colorsFor(element), textNodes: textNodesFor(element) }, '*');
  }

  window.addEventListener('message', event => {
    const packet = event.data;
    if (event.source !== parent || !packet || packet.channel !== channel) return;
    if (packet.type === 'mockup-select-mode' && typeof packet.enabled === 'boolean') {
      enabled = packet.enabled;
      highlight(selected);
    } else if (packet.type === 'mockup-select-parent' && enabled && selected) {
      select(selected.parentElement);
    } else if (packet.type === 'mockup-color-preview' && Array.isArray(packet.changes)) {
      window.__mockupStudioColors?.setPreview(packet.changes);
    } else if (packet.type === 'mockup-text-preview' && Array.isArray(packet.changes)) {
      window.__mockupStudioTexts?.setPreview(packet.changes);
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
    parent.postMessage({ type: 'mockup-selection', channel, selection: null, colors: {}, textNodes: [] }, '*');
  }, true);
  document.addEventListener('scroll', () => highlight(hovered || selected), true);
  window.addEventListener('resize', () => highlight(hovered || selected));
  window.addEventListener('mockup-text-updated', () => highlight(hovered || selected));
})();

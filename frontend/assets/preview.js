// Trusted preview controls. Generated code remains in the opaque child iframe.
(() => {
  const stage = document.getElementById('preview-stage');
  const box = document.getElementById('preview-window');
  const frame = document.getElementById('design-frame');
  const dimensions = document.getElementById('viewport-size');
  const resizable = document.body.dataset.resizable === 'true';
  const channel = document.body.dataset.editorChannel;
  if (channel) {
    let selecting = false;
    const parentButton = document.getElementById('select-parent');
    const sendMode = () => frame.contentWindow.postMessage({type: 'mockup-select-mode', channel, enabled: selecting}, '*');
    frame.addEventListener('load', sendMode);
    window.addEventListener('message', event => {
      const packet = event.data;
      if (!packet || packet.channel !== channel) return;
      if (event.source === parent && packet.type === 'mockup-select-mode' && typeof packet.enabled === 'boolean') {
        selecting = packet.enabled;
        parentButton.disabled = !selecting;
        sendMode();
      } else if (event.source === parent && ['mockup-color-preview', 'mockup-text-preview'].includes(packet.type) && Array.isArray(packet.changes) && packet.changes.length <= 200) {
        frame.contentWindow.postMessage(packet, '*');
      } else if (event.source === frame.contentWindow && packet.type === 'mockup-selection' && selecting) {
        const selection = packet.selection;
        if (selection !== null) {
          const limits = {selector: 2000, tag: 80, text: 500, html: 16000};
          if (!selection || Object.entries(limits).some(([key, limit]) =>
              typeof selection[key] !== 'string' || selection[key].length > limit)) return;
        }
        const properties = new Set(['background-color', 'color', 'border-color', 'fill', 'stroke']);
        const colors = {};
        if (packet.colors && typeof packet.colors === 'object') {
          Object.entries(packet.colors).slice(0, 5).forEach(([property, value]) => {
            if (properties.has(property) && typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value)) colors[property] = value;
          });
        }
        const textNodes = Array.isArray(packet.textNodes) && packet.textNodes.length <= 20 ? packet.textNodes.filter(item =>
          item && Number.isInteger(item.index) && item.index >= 0 && item.index <= 2000 && typeof item.text === 'string' && item.text.length <= 4000) : [];
        parent.postMessage({type: 'mockup-selection', channel, selection, colors, textNodes}, '*');
      }
    });
    parentButton.addEventListener('click', () => frame.contentWindow.postMessage({type: 'mockup-select-parent', channel}, '*'));
  }
  const gutter = 12, initialHeight = 606, minHeight = 278, maxHeight = 1238;
  const clamp = (value, low, high) => Math.max(low, Math.min(value, high));
  let size = null, drag = null, stageWidth = 0;

  function paint() {
    Object.assign(box.style, {
      position: 'absolute', margin: '0', maxWidth: 'none',
      left: `${size.x}px`, top: `${size.y}px`,
      width: `${size.width}px`, height: `${size.height}px`,
    });
    stage.style.height = `${Math.ceil(size.y + size.height + gutter)}px`;
    dimensions.textContent = `${frame.clientWidth} × ${frame.clientHeight} px`;
  }

  function reset() {
    if (stage.clientWidth <= gutter * 2) return;
    const available = stage.clientWidth - gutter * 2;
    const width = resizable ? available : Math.min(390 + 2, available);
    size = { x: resizable ? gutter : (stage.clientWidth - width) / 2,
             y: gutter, width, height: initialHeight };
    paint();
  }

  function resize(start, direction, dx, dy) {
    const minWidth = Math.min(280, stage.clientWidth - gutter * 2);
    size = { x: start.x, y: start.y, width: start.width, height: start.height };
    if (direction.includes('e')) {
      size.width = clamp(start.width + dx, minWidth, stage.clientWidth - gutter - start.x);
    }
    if (direction.includes('w')) {
      const right = start.x + start.width;
      size.width = clamp(start.width - dx, minWidth, right - gutter);
      size.x = right - size.width;
    }
    if (direction.includes('s')) size.height = clamp(start.height + dy, minHeight, maxHeight);
    if (direction.includes('n')) {
      const bottom = start.y + start.height;
      size.height = clamp(start.height - dy, minHeight, Math.min(maxHeight, bottom - gutter));
      size.y = bottom - size.height;
    }
    paint();
  }

  const observer = new ResizeObserver(() => {
    // Hidden tabs can report zero width; preserve the user's size until visible.
    if (stage.clientWidth <= gutter * 2 || stage.clientWidth === stageWidth) return;
    stageWidth = stage.clientWidth;
    if (!size || !resizable) { reset(); return; }
    const available = Math.max(1, stageWidth - gutter * 2);
    size.width = Math.min(size.width, available);
    size.x = clamp(size.x, gutter, Math.max(gutter, stageWidth - gutter - size.width));
    paint();
  });
  observer.observe(stage);
  reset();
  if (!resizable) return;

  function finish(event) {
    if (!drag || (event.pointerId !== undefined && event.pointerId !== drag.pointerId)) return;
    const { handle, pointerId } = drag;
    drag = null;
    document.body.classList.remove('resizing');
    document.body.style.cursor = '';
    if (handle.hasPointerCapture(pointerId)) handle.releasePointerCapture(pointerId);
  }

  document.getElementById('reset-size').addEventListener('click', reset);
  document.querySelectorAll('.resize-handle').forEach(handle => {
    handle.addEventListener('pointerdown', event => {
      if (event.button !== 0 || !size) return;
      event.preventDefault();
      drag = { ...size, clientX: event.clientX, clientY: event.clientY,
               pointerId: event.pointerId, handle, direction: handle.dataset.direction };
      handle.setPointerCapture(event.pointerId);
      document.body.style.cursor = getComputedStyle(handle).cursor;
      document.body.classList.add('resizing');
    });
    handle.addEventListener('pointermove', event => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      resize(drag, drag.direction, event.clientX - drag.clientX, event.clientY - drag.clientY);
    });
    handle.addEventListener('pointerup', finish);
    handle.addEventListener('pointercancel', finish);
    handle.addEventListener('lostpointercapture', finish);
    handle.addEventListener('dblclick', reset);
    handle.addEventListener('keydown', event => {
      const step = event.shiftKey ? 50 : 10;
      const delta = { ArrowLeft: [-step, 0], ArrowRight: [step, 0],
                      ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key];
      const direction = handle.dataset.direction;
      if (!delta || !size || (delta[0] && !/[ew]/.test(direction)) ||
          (delta[1] && !/[ns]/.test(direction))) return;
      event.preventDefault();
      resize(size, direction, ...delta);
    });
  });
  window.addEventListener('blur', finish);
})();

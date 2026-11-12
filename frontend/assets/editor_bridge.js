// This component contains trusted code only. Model HTML stays in an opaque iframe.
export default function({data, parentElement, setTriggerValue}) {
  const frame = parentElement.querySelector('iframe');
  let observer = null;
  const syncMode = () => {
    frame.contentWindow?.postMessage({type: 'mockup-select-mode', channel: data.token, enabled: data.selecting === true}, '*');
    frame.contentWindow?.postMessage({type: 'mockup-color-preview', channel: data.token, changes: data.colorPreview || []}, '*');
    frame.contentWindow?.postMessage({type: 'mockup-text-preview', channel: data.token, changes: data.textPreview || []}, '*');
  };
  const measure = () => {
    const document = frame.contentDocument;
    if (!document?.body) return;
    frame.style.height = `${Math.ceil(document.body.getBoundingClientRect().height)}px`;
  };
  const loaded = () => {
    observer?.disconnect();
    if (frame.contentDocument?.body) {
      observer = new ResizeObserver(measure);
      observer.observe(frame.contentDocument.body);
      measure();
    }
    syncMode();
  };
  const receive = event => {
    const packet = event.data;
    if (event.source !== frame.contentWindow || !packet || packet.type !== 'mockup-selection' ||
        packet.channel !== data.token || !data.selecting) return;
    const selection = packet.selection;
    if (selection !== null) {
      if (!selection || typeof selection !== 'object') return;
      const limits = {selector: 2000, tag: 80, text: 500, html: 16000};
      if (Object.entries(limits).some(([key, limit]) => typeof selection[key] !== 'string' || selection[key].length > limit)) return;
      if (!selection.selector || !selection.tag || !selection.html) return;
    }
    const colors = {};
    const properties = new Set(['background-color', 'color', 'border-color', 'fill', 'stroke']);
    if (packet.colors && typeof packet.colors === 'object') {
      Object.entries(packet.colors).slice(0, 5).forEach(([property, value]) => {
        if (properties.has(property) && typeof value === 'string' && /^#[0-9a-f]{6}$/i.test(value)) colors[property] = value;
      });
    }
    const textNodes = Array.isArray(packet.textNodes) && packet.textNodes.length <= 20 ? packet.textNodes.filter(item =>
      item && Number.isInteger(item.index) && item.index >= 0 && item.index <= 2000 && typeof item.text === 'string' && item.text.length <= 4000) : [];
    setTriggerValue('selected', {revision: data.revision, selection, colors, textNodes});
  };
  window.addEventListener('message', receive);
  frame.addEventListener('load', loaded);
  if (frame.dataset.revision !== data.revision) {
    frame.dataset.revision = data.revision;
    frame.srcdoc = data.document;
  } else {
    loaded();
  }
  return () => {
    observer?.disconnect();
    window.removeEventListener('message', receive);
    frame.removeEventListener('load', loaded);
  };
}

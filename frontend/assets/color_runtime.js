// Intentional local color settings. Included in accepted HTML for persistence.
(() => {
  const properties = new Set(['background-color', 'color', 'border-color', 'fill', 'stroke']);
  const token = '(?:#[A-Za-z_][\\w-]*|[A-Za-z][\\w-]*(?::nth-of-type\\([1-9]\\d*\\))?)';
  const selectorPattern = new RegExp(`^${token}(?: > ${token})*$`);
  const checked = rules => Array.isArray(rules) && rules.length <= 200 ? rules.filter(rule =>
    rule && typeof rule.selector === 'string' && rule.selector.length <= 2000 &&
    selectorPattern.test(rule.selector) && !['html', 'body'].includes(rule.selector.toLowerCase()) &&
    properties.has(rule.property) && typeof rule.value === 'string' && /^#[0-9a-f]{6}$/i.test(rule.value)) : [];
  let data = [];
  try { data = checked(JSON.parse(document.querySelector('script[data-mockup-local-colors="data"]')?.textContent || '[]')); }
  catch { /* Ignore malformed settings in untrusted source. */ }
  if (window.__mockupStudioColors?.version === 1) {
    window.__mockupStudioColors.loadAccepted(data);
    return;
  }
  let accepted = data, preview = [], queued = false;
  const saved = new Map();
  const probe = document.createElement('span').style;
  const observer = new MutationObserver(schedule);
  const observe = () => observer.observe(document.documentElement, {
    childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class', 'id'],
  });
  function schedule() {
    if (queued) return;
    queued = true;
    queueMicrotask(() => { queued = false; paint(); });
  }
  function paint() {
    observer.disconnect();
    const rules = new Map();
    [...accepted, ...preview].forEach(rule => rules.set(`${rule.selector}|${rule.property}`, rule));
    const desired = new Map();
    rules.forEach(rule => {
      let nodes;
      try { nodes = document.querySelectorAll(rule.selector); } catch { return; }
      // A color target must stay unique; never recolor a whole shared class.
      if (nodes.length !== 1) return;
      const node = nodes[0];
      if (!desired.has(node)) desired.set(node, new Map());
      desired.get(node).set(rule.property, rule.value);
      if (rule.property === 'background-color') desired.get(node).set('background-image', 'none');
    });
    saved.forEach((original, node) => {
      original.forEach((value, property) => {
        if (desired.get(node)?.has(property)) return;
        if (node.isConnected) {
          if (value[0]) node.style.setProperty(property, value[0], value[1]);
          else node.style.removeProperty(property);
        }
        original.delete(property);
      });
      if (!original.size || !node.isConnected) saved.delete(node);
    });
    desired.forEach((values, node) => {
      if (!saved.has(node)) saved.set(node, new Map());
      const original = saved.get(node);
      values.forEach((value, property) => {
        if (!original.has(property)) original.set(property, [node.style.getPropertyValue(property), node.style.getPropertyPriority(property)]);
        probe.setProperty(property, value, 'important');
        const normalized = probe.getPropertyValue(property);
        if (node.style.getPropertyValue(property) !== normalized || node.style.getPropertyPriority(property) !== 'important') {
          node.style.setProperty(property, normalized, 'important');
        }
      });
    });
    observe();
  }
  window.__mockupStudioColors = {
    version: 1,
    setPreview(rules) { preview = checked(rules); schedule(); },
    loadAccepted(rules) { accepted = checked(rules); schedule(); },
  };
  observe();
  schedule();
})();

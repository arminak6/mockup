// Intentional plain-text settings, retained in accepted standalone HTML.
(() => {
  const token = '(?:#[A-Za-z_][\\w-]*|[A-Za-z][\\w-]*(?::nth-of-type\\([1-9]\\d*\\))?)';
  const selectorPattern = new RegExp(`^${token}(?: > ${token})*$`);
  const excluded = new Set(['script', 'style', 'template', 'noscript', 'textarea', 'input', 'select', 'option']);
  const checked = rules => Array.isArray(rules) && rules.length <= 200 ? rules.filter(rule =>
    rule && typeof rule.selector === 'string' && rule.selector.length <= 2000 &&
    selectorPattern.test(rule.selector) && !['html', 'body'].includes(rule.selector.toLowerCase()) &&
    Number.isInteger(rule.index) && rule.index >= 0 && rule.index <= 2000 &&
    typeof rule.value === 'string' && rule.value.length <= 4000 && !rule.value.includes('\0')) : [];
  let data = [];
  try { data = checked(JSON.parse(document.querySelector('script[data-mockup-local-text="data"]')?.textContent || '[]')); }
  catch { /* Ignore malformed settings in untrusted source. */ }
  if (window.__mockupStudioTexts?.version === 1) {
    window.__mockupStudioTexts.loadAccepted(data);
    return;
  }
  let accepted = data, preview = [], queued = false;
  const saved = new Map();
  const observer = new MutationObserver(schedule);
  const observe = () => observer.observe(document.documentElement, {childList: true, characterData: true, subtree: true});
  function schedule() {
    if (queued) return;
    queued = true;
    queueMicrotask(() => { queued = false; paint(); });
  }
  function paint() {
    observer.disconnect();
    let changed = false;
    const rules = new Map(), desired = new Map();
    [...accepted, ...preview].forEach(rule => rules.set(`${rule.selector}|${rule.index}`, rule));
    rules.forEach(rule => {
      let nodes;
      try { nodes = document.querySelectorAll(rule.selector); } catch { return; }
      if (nodes.length !== 1 || excluded.has(nodes[0].localName)) return;
      const node = nodes[0].childNodes[rule.index];
      if (node?.nodeType === Node.TEXT_NODE) desired.set(node, rule.value);
    });
    saved.forEach((original, node) => {
      if (desired.has(node) && node.isConnected) return;
      if (node.isConnected && node.data !== original) { node.data = original; changed = true; }
      saved.delete(node);
    });
    desired.forEach((value, node) => {
      if (!saved.has(node)) saved.set(node, node.data);
      const original = saved.get(node);
      const prefix = original.match(/^\s*/)[0];
      const suffix = original.trim() ? original.match(/\s*$/)[0] : '';
      const replacement = prefix + value + suffix;
      if (node.data !== replacement) { node.data = replacement; changed = true; }
    });
    observe();
    if (changed) window.dispatchEvent(new Event('mockup-text-updated'));
  }
  window.__mockupStudioTexts = {
    version: 1,
    setPreview(rules) { preview = checked(rules); schedule(); },
    loadAccepted(rules) { accepted = checked(rules); schedule(); },
  };
  observe();
  schedule();
})();

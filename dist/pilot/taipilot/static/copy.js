// navigator.clipboard exists only on secure pages (https or 127.0.0.1); the office computer reaches this page over plain http, so fall back to a hidden field.
async function copyText(text) {
  if (window.isSecureContext && navigator.clipboard) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) { /* fall through */ }
  }
  const t = document.createElement('textarea');
  t.value = text; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
  document.body.appendChild(t); t.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
  t.remove();
  return ok;
}
document.querySelectorAll('.copy').forEach(b => b.addEventListener('click', async () => {
  const ok = await copyText(b.dataset.value);
  b.textContent = ok ? 'Copied' : 'Not copied: select the value and press Command-C';
  b.classList.toggle('done', ok);
  setTimeout(() => { b.textContent = 'Copy'; b.classList.remove('done'); }, ok ? 1500 : 4000);
}));
document.querySelectorAll('.ts').forEach(td => { td.textContent = new Date(td.dataset.ts * 1000).toLocaleString(); });

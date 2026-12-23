(() => {
  const me = document.currentScript, doc = me.dataset.doc, approved = me.dataset.status === 'approved', approver = me.dataset.approver === '1';
  const csrf = document.querySelector('meta[name=csrf]').content;
  const rows = [...document.querySelectorAll('tr.field')], msg = document.getElementById('msg');
  let cur = 0, editing = null;

  const say = (t, err) => { msg.textContent = t; msg.className = err ? 'err' : ''; };
  const needs = r => r.dataset.needs === '1';
  async function post(path, body) {
    const r = await fetch(`/doc/${doc}/${path}`, {method: 'POST', headers: {'content-type': 'application/json', 'x-csrf': csrf}, body: JSON.stringify(body || {})});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || 'failed');
    return j;
  }
  function outline(r) {
    document.querySelectorAll('.outline').forEach(o => o.hidden = true);
    let b = null;
    try { b = r.dataset.bbox ? JSON.parse(r.dataset.bbox) : null; } catch (e) { b = null; }
    const box = document.querySelector(`.pagebox[data-page="${r.dataset.page || 0}"]`);
    if (!b || !box) return;
    const o = box.querySelector('.outline');
    o.style.left = b[0] / 10 + '%'; o.style.top = b[1] / 10 + '%'; o.style.width = (b[2] - b[0]) / 10 + '%'; o.style.height = (b[3] - b[1]) / 10 + '%';
    o.hidden = false;
    o.scrollIntoView({block: 'center', behavior: 'instant'});
  }
  function go(i) {
    cur = Math.max(0, Math.min(rows.length - 1, i));
    rows.forEach(r => r.classList.remove('current'));
    rows[cur].classList.add('current'); rows[cur].focus({preventScroll: false});
    outline(rows[cur]);
  }
  function apply(fields) {
    for (const r of rows) {
      const f = fields[r.dataset.path]; if (!f) continue;
      r.querySelector('.val').value = f.value || '';
      r.dataset.needs = f.needs ? '1' : '0'; r.classList.toggle('open', f.needs); r.classList.toggle('flagged', f.flags.length > 0);
      r.querySelector('.why').innerHTML = '';
      for (const fl of f.flags) {
        const s = document.createElement('span'); s.className = 'flag ' + fl.level; s.textContent = fl.msg; r.querySelector('.why').appendChild(s);
        if (fl.kind === 'printed' && !approved) s.append(' ', usePrintedButton());
      }
      const ok = document.createElement('span'); ok.className = 'ok'; ok.textContent = 'confirmed'; ok.hidden = f.needs || !f.flags.length; r.querySelector('.why').appendChild(ok);
    }
  }
  function usePrintedButton() { const b = document.createElement('button'); b.type = 'button'; b.className = 'useprinted'; b.textContent = 'Use the printed text'; return b; }
  async function usePrinted(row) {
    try { apply((await post('field', {action: 'printed', path: row.dataset.path})).fields); say('Used the printed text.'); } catch (e) { say(e.message, true); }
    row.focus();
  }
  const nextOpen = from => { for (let k = 1; k <= rows.length; k++) { const i = (from + k) % rows.length; if (needs(rows[i])) return i; } return -1; };
  const remaining = () => rows.filter(needs).length;

  async function confirm() {
    try { apply((await post('field', {action: 'confirm', path: rows[cur].dataset.path})).fields); } catch (e) { return say(e.message, true); }
    const n = nextOpen(cur);
    if (n >= 0) { go(n); say(`${remaining()} flagged field(s) left`); } else say(approver ? 'All flagged fields confirmed. Press Enter to approve the form.' : 'All flagged fields confirmed. A reviewer approves this form.');
  }
  async function approve() {
    try { await post('approve'); } catch (e) { return say(e.message, true); }
    say('Approved.'); location.reload();
  }
  function edit() {
    const inp = rows[cur].querySelector('.val'); inp.dataset.stored = inp.value; editing = inp; inp.readOnly = false; inp.focus(); inp.select();
  }
  async function endEdit(save) {
    const inp = editing; editing = null; inp.readOnly = true;
    if (!save) { inp.value = inp.dataset.stored; rows[cur].focus(); return; }
    try { apply((await post('field', {action: 'correct', path: rows[cur].dataset.path, value: inp.value})).fields); say('Saved the correction.'); } catch (e) { inp.value = inp.dataset.stored; say(e.message, true); }
    rows[cur].focus();
  }

  rows.forEach((r, i) => r.addEventListener('focus', () => { if (cur !== i || !r.classList.contains('current')) { cur = i; rows.forEach(x => x.classList.remove('current')); r.classList.add('current'); outline(r); } }));
  document.addEventListener('keydown', e => {
    if (editing) {
      if (e.key === 'Enter') { e.preventDefault(); endEdit(true); } else if (e.key === 'Escape') { e.preventDefault(); endEdit(false); }
      return;
    }
    if (approved || e.metaKey || e.ctrlKey || e.altKey || !e.target.closest('tr.field')) return;
    if (e.key === 'ArrowDown' || e.key === 'j') { e.preventDefault(); go(cur + 1); }
    else if (e.key === 'ArrowUp' || e.key === 'k') { e.preventDefault(); go(cur - 1); }
    else if (e.key === 'n') { const n = nextOpen(cur); if (n >= 0) go(n); else say('No flagged field is waiting.'); }
    else if (e.key === 'f') { e.preventDefault(); edit(); }
    else if (e.key === 'Enter') {
      e.preventDefault();
      if (needs(rows[cur])) confirm();
      else if (remaining()) { say(`${remaining()} flagged field(s) must be confirmed first. Press N.`, true); go(nextOpen(cur)); }
      else if (approver) approve();
      else say('A reviewer approves this form.');
    }
  });
  document.getElementById('fields').addEventListener('click', e => { const b = e.target.closest('button.useprinted'); if (b) usePrinted(b.closest('tr.field')); });
  const btn = document.getElementById('approve'); if (btn) btn.addEventListener('click', approve);
  // The hand-off sheet links each number here as ?field=<path>: open on that box, outlined on the page image.
  const wanted = rows.findIndex(r => r.dataset.path === new URLSearchParams(location.search).get('field'));
  if (wanted >= 0) go(wanted);
  else if (rows.length) { const first = nextOpen(-1); go(first >= 0 ? first : 0); }
})();

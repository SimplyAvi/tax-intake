(() => {
  const me = document.currentScript, doc = me.dataset.doc, approved = me.dataset.status === 'approved', approver = me.dataset.approver === '1';
  const csrf = document.querySelector('meta[name=csrf]').content;
  const fieldsBox = document.getElementById('fields'), msg = document.getElementById('msg'), pagesEl = document.getElementById('pages');
  const original = document.getElementById('original'), pageNo = document.getElementById('pageno'), zoomBtn = document.getElementById('zoom');
  const showPaths = (me.dataset.show || '').split(',').filter(Boolean);
  const ZOOMS = [2, 3, 4];
  let rows = [], cur = 0, editing = null, zoom = 1;

  const collect = () => {
    rows = [...fieldsBox.querySelectorAll('.field')];
    // The server may run on another time zone than the person reading, so a change's time is shown in the browser's own.
    fieldsBox.querySelectorAll('time[data-ts]').forEach(t => { t.textContent = new Date(t.dataset.ts * 1000).toLocaleString(undefined, {month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'}); });
  };
  const say = (t, err) => { msg.textContent = t; msg.className = err ? 'err' : ''; };
  const needs = r => r.dataset.needs === '1';
  const remaining = () => rows.filter(needs).length;
  const byPath = p => rows.find(r => r.dataset.path === p);
  async function post(path, body) {
    const r = await fetch(`/doc/${doc}/${path}`, {method: 'POST', headers: {'content-type': 'application/json', 'x-csrf': csrf}, body: JSON.stringify(body || {})});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || 'failed');
    return j;
  }

  function setZoom(z) {
    zoom = z; pagesEl.style.width = z === 1 ? '100%' : `${z * 100}%`;
    zoomBtn.textContent = `Zoom ${ZOOMS[(ZOOMS.indexOf(z) + 1) % ZOOMS.length]}\u00d7`;
  }
  const bboxOf = r => { try { return r.dataset.bbox ? JSON.parse(r.dataset.bbox) : null; } catch (e) { return null; } };
  function draw(r, kind, text) {
    const b = bboxOf(r), box = document.querySelector(`.pagebox[data-page="${r.dataset.page || 0}"]`);
    if (!b || !box) return null;
    const o = document.createElement('div'); o.className = `outline ${kind}`;
    o.style.left = b[0] / 10 + '%'; o.style.top = b[1] / 10 + '%'; o.style.width = (b[2] - b[0]) / 10 + '%'; o.style.height = (b[3] - b[1]) / 10 + '%';
    const t = document.createElement('span'); t.className = 'otag'; t.textContent = text; if (b[1] < 60 || kind !== 'now') t.classList.add('below'); if (b[0] > 600) t.classList.add('right');  // other boxes' tags sit under their outline, away from the current value's tag; right-hand boxes grow leftwards, inside the page
    o.appendChild(t); box.appendChild(o);
    return o;
  }
  function outline(r, many) {
    document.querySelectorAll('.outline').forEach(o => o.remove());
    const label = x => x.dataset.label;
    for (const p of many || []) { const x = byPath(p); if (x && x !== r) draw(x, 'check', label(x)); }
    for (const p of (r.dataset.uses || '').split(',').filter(Boolean)) { const x = byPath(p); if (x) draw(x, 'uses', `Used by the check: ${label(x)}`); }
    const o = draw(r, 'now', label(r));
    const pid = document.querySelector(`.pagebox[data-page="${r.dataset.page || 0}"]`);
    if (pid) { original.href = `/page/${pid.dataset.id}.img`; pageNo.textContent = `Page ${(+r.dataset.page || 0) + 1} of ${document.querySelectorAll('.pagebox').length}`; }
    if (o) o.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  }
  function go(i, many) {
    cur = Math.max(0, Math.min(rows.length - 1, i));
    rows.forEach(r => r.classList.remove('current'));
    rows[cur].classList.add('current'); rows[cur].focus({preventScroll: true});
    rows[cur].scrollIntoView({block: 'nearest', behavior: 'instant'});
    outline(rows[cur], many);
  }
  function counts() {
    const n = remaining(), read = rows.filter(r => r.querySelector('.val').value), found = read.filter(r => r.dataset.match === 'found').length;
    const c = document.getElementById('counts');
    if (c) c.innerHTML = `${found} of ${read.length} values match the page` + (n ? ` \u00b7 <strong class="need">${n} need you</strong>` : '');
    const btn = document.getElementById('approve'); if (btn) btn.disabled = n > 0;
  }
  function apply(fields) {
    const at = rows[cur] && rows[cur].dataset.path;
    for (const r of rows) {
      const f = fields[r.dataset.path]; if (!f || (editing && r.contains(editing))) continue;  // a row being typed into keeps its input; its own save rebuilds it
      const t = document.createElement('template'); t.innerHTML = f.html.trim();
      r.replaceWith(t.content.firstElementChild);
    }
    collect();
    const i = rows.findIndex(r => r.dataset.path === at); if (i >= 0) { cur = i; rows[cur].classList.add('current'); }
    counts();
  }
  const nextOpen = from => { for (let k = 1; k <= rows.length; k++) { const i = (from + k) % rows.length; if (needs(rows[i])) return i; } return -1; };

  async function act(action, row) {
    cur = rows.indexOf(row);
    try { apply((await post('field', {action, path: row.dataset.path})).fields); } catch (e) { say(e.message, true); rows[cur].focus(); return false; }
    return true;
  }
  async function confirm() {
    if (!await act('confirm', rows[cur])) return;
    if (editing) return;  // a Correct opened while the save was in flight keeps the current row and the focus
    const n = nextOpen(cur);
    if (n >= 0) { go(n); say(`${remaining()} flagged field(s) left`); } else { rows[cur].focus(); say(approver ? 'All flagged fields confirmed. Press Enter to approve the form.' : 'All flagged fields confirmed. A reviewer approves this form.'); }
  }
  async function settled(action, row, text) {
    if (await act(action, row)) say(text);
    if (!editing) rows[cur].focus();
  }
  async function approve() {
    try { await post('approve'); } catch (e) { return say(e.message, true); }
    say('Approved.'); location.reload();
  }
  function edit(row) {
    cur = rows.indexOf(row); rows.forEach(r => r.classList.remove('current')); row.classList.add('current'); outline(row);
    const inp = row.querySelector('.val'); inp.dataset.stored = inp.value; inp.dataset.path = row.dataset.path; editing = inp; inp.readOnly = false; inp.focus(); inp.select();
    say('Type the value the page shows. Enter saves it; Esc leaves it as it was.');
  }
  async function endEdit(save) {
    // The edited row is named by its path: the current row may have moved since the edit opened, and a save reply rebuilds rows.
    const inp = editing, path = inp.dataset.path; editing = null; inp.readOnly = true;
    const back = () => { const r = byPath(path); if (r) { cur = rows.indexOf(r); r.focus(); } };
    if (!save) { inp.value = inp.dataset.stored; back(); return; }
    try { apply((await post('field', {action: 'correct', path, value: inp.value})).fields); say('Saved the correction.'); } catch (e) { inp.value = inp.dataset.stored; say(e.message, true); }
    if (!editing) back();
  }

  fieldsBox.addEventListener('focusin', e => {
    const r = e.target.closest('.field'); if (!r || editing) return;
    const i = rows.indexOf(r);
    if (i >= 0 && (cur !== i || !r.classList.contains('current'))) { cur = i; rows.forEach(x => x.classList.remove('current')); r.classList.add('current'); outline(r); }
  });
  fieldsBox.addEventListener('click', e => {
    const b = e.target.closest('button'), row = e.target.closest('.field'); if (!row) return;
    if (!b) return;
    // A button moves the current row, so an open edit ends first; its text would otherwise be saved into the row the button chose.
    if (editing) endEdit(false);
    if (b.classList.contains('source')) { if (zoom === 1) setZoom(2); go(rows.indexOf(row)); }
    else if (approved) return;
    else if (b.classList.contains('keep')) { cur = rows.indexOf(row); confirm(); }
    else if (b.classList.contains('useother')) settled('other', row, 'Used the other reading.');
    else if (b.classList.contains('useprinted')) settled('printed', row, 'Used the printed text.');
    else if (b.classList.contains('correct')) edit(row);
  });
  fieldsBox.addEventListener('dblclick', e => {
    const row = e.target.closest('.field');
    if (!row || !e.target.closest('.fline')) return;
    if (approved) return say(approver ? 'This form is approved. Press Reopen for changes to correct a value.' : 'This form is approved. A reviewer can reopen it to change a value.');
    if (!row.querySelector('button.correct')) return;
    if (editing) {
      if (row.contains(editing)) return;  // inside the open value a double-click selects a word, as in any text box
      endEdit(false);
    }
    edit(row);
  });
  document.addEventListener('keydown', e => {
    if (editing) {
      if (e.key === 'Enter') { e.preventDefault(); endEdit(true); } else if (e.key === 'Escape') { e.preventDefault(); endEdit(false); }
      return;
    }
    if (approved || e.metaKey || e.ctrlKey || e.altKey || !e.target.classList || !e.target.classList.contains('field')) return;
    if (e.key === 'ArrowDown' || e.key === 'j') { e.preventDefault(); go(cur + 1); }
    else if (e.key === 'ArrowUp' || e.key === 'k') { e.preventDefault(); go(cur - 1); }
    else if (e.key === 'n') { const n = nextOpen(cur); if (n >= 0) go(n); else say('No flagged field is waiting.'); }
    else if (e.key === 'f') { e.preventDefault(); if (e.target.querySelector('.correct')) edit(rows[cur]); }
    else if (e.key === 'Enter') {
      e.preventDefault();
      if (needs(rows[cur])) confirm();
      else if (remaining()) { say(`${remaining()} flagged field(s) must be confirmed first. Press N.`, true); go(nextOpen(cur)); }
      else if (approver) approve();
      else say('A reviewer approves this form.');
    }
  });
  document.getElementById('fit').addEventListener('click', () => { setZoom(1); if (rows[cur]) outline(rows[cur]); });
  zoomBtn.addEventListener('click', () => { setZoom(ZOOMS[(ZOOMS.indexOf(zoom) + 1) % ZOOMS.length]); if (rows[cur]) outline(rows[cur]); });
  const btn = document.getElementById('approve'); if (btn) btn.addEventListener('click', approve);

  collect();
  // Links from the entry sheet (?field=<path>) and from a check (?show=<paths>) open on that box, outlined on the page image.
  const wanted = rows.findIndex(r => r.dataset.path === new URLSearchParams(location.search).get('field'));
  const shown = rows.findIndex(r => showPaths.includes(r.dataset.path));
  if (wanted >= 0) go(wanted);
  else if (shown >= 0) go(shown, showPaths);
  else if (rows.length) { const first = nextOpen(-1); go(first >= 0 ? first : 0); }
  counts();
})();

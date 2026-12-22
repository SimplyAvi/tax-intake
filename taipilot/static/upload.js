(() => {
  const csrf = document.querySelector('meta[name=csrf]').content;
  const drop = document.getElementById('drop'), pick = document.getElementById('pick'), notes = document.getElementById('notes');
  async function send(files) {
    const fd = new FormData();
    for (const f of files) fd.append('files', f);
    fd.append('client_id', document.getElementById('client').value);
    fd.append('new_client', document.getElementById('newclient').value);
    const r = await fetch('/upload', {method: 'POST', body: fd, headers: {'x-csrf': csrf}});
    const j = await r.json().catch(() => ({error: 'upload failed'}));
    for (const n of (j.notes || [j.error])) { const li = document.createElement('li'); li.textContent = n; notes.appendChild(li); }
    if (r.ok) setTimeout(() => location.reload(), 1200);
  }
  ['dragenter', 'dragover'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', ev => send(ev.dataTransfer.files));
  pick.addEventListener('change', () => send(pick.files));
})();

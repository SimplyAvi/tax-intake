(() => {
  const find = document.getElementById('find'), which = document.getElementById('which'), letter = document.getElementById('letter'), shown = document.getElementById('shown');
  if (!find) return;
  const rows = [...document.querySelectorAll('label.client')];
  function apply() {
    const q = find.value.toLowerCase().trim();
    let n = 0;
    for (const r of rows) {
      const text = r.textContent.toLowerCase(), ticked = r.querySelector('input').checked;
      let ok;
      if (q.includes(',')) {  // "Last, First": words before the comma are in the last name
        const [l, f] = q.split(',').map(s => s.trim().split(/\s+/).filter(Boolean));
        const last = r.dataset.last.toLowerCase(), first = text.replace(last, '').replace(r.dataset.no.toLowerCase(), '');
        ok = l.every(w => last.includes(w)) && f.every(w => first.includes(w));
      } else ok = q.split(/\s+/).filter(Boolean).every(w => text.includes(w) || r.dataset.no.toLowerCase().endsWith(w.replace(/^c-/, '')));
      ok = ok && (which.value === 'all' || (which.value === 'ticked') === ticked) && (!letter.value || r.dataset.last.toUpperCase().startsWith(letter.value));
      r.hidden = !ok; if (ok) n++;
    }
    shown.textContent = `${n} of ${rows.length} clients shown`;
  }
  [find, which, letter].forEach(e => e.addEventListener('input', apply)); apply();
})();

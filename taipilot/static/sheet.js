(() => {
  // Source opens the crop under its row; the image is fetched only when asked for, so each look at a crop is one logged read of the page.
  document.querySelectorAll('button.source').forEach(b => b.addEventListener('click', () => {
    const row = document.getElementById(b.getAttribute('aria-controls')), img = row.querySelector('img');
    const open = row.hidden;
    if (open && !img.src) img.src = img.dataset.src;
    row.hidden = !open; b.setAttribute('aria-expanded', String(open));
  }));
  const find = document.getElementById('sheetfind'), count = document.getElementById('sheetcount');
  if (!find) return;
  const rows = [...document.querySelectorAll('tr.sheetrow')];
  find.addEventListener('input', () => {
    const words = find.value.toLowerCase().split(/\s+/).filter(Boolean);
    let n = 0;
    for (const r of rows) {
      const ok = words.every(w => r.textContent.toLowerCase().includes(w)); r.hidden = !ok;
      const crop = r.nextElementSibling && r.nextElementSibling.classList.contains('croprow') ? r.nextElementSibling : null;
      if (crop && !ok) crop.hidden = true;
      if (ok) n++;
    }
    count.textContent = words.length ? `${n} of ${rows.length} values shown` : '';
  });
})();

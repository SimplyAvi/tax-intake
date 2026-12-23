(() => {
  const list = document.getElementById('typelist'), filter = document.getElementById('typefilter'), none = document.getElementById('typenone');
  const picked = document.getElementById('picked'), box = document.getElementById('formtype');
  const buttons = [document.getElementById('readbtn'), document.getElementById('handbtn')];
  filter.addEventListener('input', () => {
    const words = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
    let n = 0;
    for (const li of list.children) { const ok = words.every(w => li.dataset.name.includes(w)); li.hidden = !ok; if (ok) n++; }
    none.hidden = n > 0;
  });
  list.addEventListener('change', e => {
    picked.textContent = e.target.closest('label').querySelector('strong').textContent;
    buttons.forEach(b => { b.disabled = false; });
    box.open = false;
  });
  // The hand button sends no read=1, so the server types the boxes by hand.
})();

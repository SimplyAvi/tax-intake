(() => {
  const find = document.getElementById('find'), only = document.getElementById('onlymine'), shown = document.getElementById('shown');
  if (!find) return;
  const rows = [...document.querySelectorAll('label.client')];
  function apply() {
    const words = find.value.toLowerCase().split(/\s+/).filter(Boolean);
    let n = 0;
    for (const r of rows) {
      const ok = words.every(w => r.textContent.toLowerCase().includes(w)) && (!only.checked || r.querySelector('input').checked);
      r.hidden = !ok; if (ok) n++;
    }
    shown.textContent = `${n} of ${rows.length} clients shown`;
  }
  find.addEventListener('input', apply); only.addEventListener('change', apply); apply();
})();

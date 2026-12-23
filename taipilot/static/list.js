(() => {
  // The lists filter on a change of a drop-down, and show dates in the person's own format.
  document.querySelectorAll('form.filterbar select, form:not(.inline) select.auto').forEach(s => s.addEventListener('change', () => s.form.submit()));
  document.querySelectorAll('td.day').forEach(td => {
    if (td.dataset.ts) td.textContent = new Date(td.dataset.ts * 1000).toLocaleDateString(undefined, {month: 'short', day: 'numeric'});
  });
})();

(() => {
  document.querySelectorAll('button[data-show]').forEach(b => b.addEventListener('click', () => {
    const f = document.querySelector(`[name=${b.dataset.show}]`), shown = f.type === 'text';
    f.type = shown ? 'password' : 'text'; b.textContent = shown ? 'Show' : 'Hide';
  }));
  const code = document.querySelector('input.code');
  if (code) code.addEventListener('input', () => { code.value = code.value.replace(/\D/g, '').slice(0, 6); });
})();

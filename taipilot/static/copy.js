document.querySelectorAll('.copy').forEach(b => b.addEventListener('click', async () => {
  await navigator.clipboard.writeText(b.dataset.value);
  b.textContent = 'Copied'; b.classList.add('done');
  setTimeout(() => { b.textContent = 'Copy'; b.classList.remove('done'); }, 1500);
}));
document.querySelectorAll('.ts').forEach(td => { td.textContent = new Date(td.dataset.ts * 1000).toLocaleString(); });

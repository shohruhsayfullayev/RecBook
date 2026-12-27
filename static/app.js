document.querySelectorAll('img').forEach(image => {
  function display() {
    if (!image.naturalWidth) image.hidden = true;
    image.closest('.cover')?.classList.add('loaded');
  }
  image.onload = image.onerror = display;
  if (image.complete) display();
});
document.querySelectorAll('.row').forEach(row => {
  const rail = row.querySelector('.rail');
  const prev = row.querySelector('.prev');
  const next = row.querySelector('.next');
  function refresh() {
    prev.disabled = rail.scrollLeft < 2;
    next.disabled = rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 2;
  }
  prev.onclick = () => rail.scrollBy({left: -rail.clientWidth});
  next.onclick = () => rail.scrollBy({left: rail.clientWidth});
  rail.onscroll = refresh;
  new ResizeObserver(refresh).observe(rail);
  refresh();
});
const dots = document.querySelectorAll('.dots button');
dots.forEach((button, i) => {
  button.onclick = () => {
    document.querySelectorAll('.hero article').forEach((slide, j) => {
      slide.hidden = i !== j;
      dots[j].setAttribute('aria-pressed', i === j);
    });
  };
});
const locale = document.querySelector('.locale');
if (locale) {
  document.addEventListener('click', event => {
    if (!locale.contains(event.target)) locale.open = false;
  });
  locale.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      locale.open = false;
      locale.querySelector('summary').focus();
    }
  });
}
const output = document.querySelector('output');
if (output && document.querySelector('[name=books]')) {
  const count = () => output.value = document.querySelectorAll('[name=books]:checked').length;
  document.addEventListener('change', count);
  count();
}
setTimeout(() => document.querySelector('.toast')?.remove(), 2600);

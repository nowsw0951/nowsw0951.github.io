// Native video controls remain available without JavaScript.
const languageLink = document.querySelector('.studio-nav .lang');
const ja = document.documentElement.lang === 'ja';
function syncSection() {
  languageLink.hash = location.hash;
}
syncSection();
window.addEventListener('hashchange', syncSection);

const autoPlayClips = 'IntersectionObserver' in window &&
  !matchMedia('(prefers-reduced-motion: reduce)').matches &&
  !navigator.connection?.saveData;
const stopped = new WeakSet();
const observer = autoPlayClips && new IntersectionObserver(entries => {
  for (const { target: clip, intersectionRatio } of entries) {
    if (intersectionRatio < 0.6) clip.pause();
    else if (!stopped.has(clip)) clip.play().catch(() => {});
  }
}, { threshold: 0.6 });

for (const video of document.querySelectorAll('.clip, .trailer')) {
  const trailer = video.classList.contains('trailer');
  const frame = document.createElement('div');
  const toggle = document.createElement('button');
  frame.className = 'player';
  toggle.className = 'play-toggle';
  video.before(frame);
  frame.append(video, toggle);
  video.controls = false;

  function label() {
    const action = video.paused ? (ja ? '再生' : 'Play') : (ja ? '一時停止' : 'Pause');
    toggle.setAttribute('aria-label', action + ' · ' + video.getAttribute('aria-label'));
    toggle.classList.toggle('playing', !video.paused);
  }
  function togglePlayback() {
    if (video.paused) {
      stopped.delete(video);
      video.play().catch(() => {
        video.controls = true;
        toggle.remove();
      });
    } else {
      stopped.add(video);
      video.pause();
    }
  }
  label();
  toggle.addEventListener('click', togglePlayback);
  video.addEventListener('click', togglePlayback);
  if (trailer) {
    video.addEventListener('play', () => {
      video.removeEventListener('click', togglePlayback);
      video.controls = true;
      if (document.activeElement === toggle) video.focus();
      toggle.remove();
      for (const other of document.querySelectorAll('.trailer')) {
        if (other !== video) other.pause();
      }
    });
  } else {
    video.addEventListener('play', label);
    video.addEventListener('pause', label);
    if (observer) observer.observe(video);
  }
}

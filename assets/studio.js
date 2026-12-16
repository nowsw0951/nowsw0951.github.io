/* Keep the optional English mini-game out of the initial media download. */
const arcade = document.querySelector('.arcade');
if(arcade){
  arcade.addEventListener('toggle', function enableGame(){
    if(!arcade.open)return;
    const script=document.createElement('script');
    script.src='/assets/cat-defence.js';
    document.body.append(script);
    arcade.removeEventListener('toggle',enableGame);
  });
}
// Use a quiet, compact player for silent gameplay loops. Without JS, controls remain native.
const ja=document.documentElement.lang==='ja';
const motion=window.matchMedia('(prefers-reduced-motion: reduce)');
const observer='IntersectionObserver' in window?new IntersectionObserver(entries=>{
  for(const {target:v,isIntersecting,intersectionRatio} of entries){
    if(isIntersecting && intersectionRatio>=0.5 && !motion.matches && !v.dataset.manual){
      v.play().catch(()=>{});
    }else if(!isIntersecting)v.pause();
  }
},{threshold:[0,.5]}):null;
document.querySelectorAll('.movie video').forEach(v=>{
  const btn=document.createElement('button');
  btn.type='button';
  const trailer=v.classList.contains('trailer');
  const title=v.getAttribute('aria-label');
  function label(){
    btn.classList.toggle('playing',!v.paused);
    const action=v.paused?(ja?'再生':'Play'):(ja?'一時停止':'Pause');
    btn.setAttribute('aria-label',action+': '+title);
  }
  label();
  v.addEventListener('play',label);
  v.addEventListener('pause',label);
  v.insertAdjacentElement('afterend',btn);
  v.controls=false;
  btn.addEventListener('click',()=>{
    v.dataset.manual='1';
    if(trailer){
      v.controls=true;
      btn.remove();
      v.focus();
    }
    if(v.paused)v.play().catch(()=>{});else v.pause();
  });
  if(trailer){
    v.addEventListener('play',()=>{v.controls=true;btn.remove()},{once:true});
    return;
  }
  observer?.observe(v);
  motion.addEventListener('change',()=>{if(motion.matches)v.pause()});
});

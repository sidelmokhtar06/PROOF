/* PROOF Nocturne · Chapter I: the threshold, and keyboard shortcuts. */
const gate = $('gate');
if (!Drawer3D) gate.classList.add('no3d');
let gateT = 0;
function showGate(){
  clearTimeout(gateT);
  gate.classList.remove('through', 'gone'); gate.hidden = false;
  gate.querySelectorAll('.g-copy>*').forEach(el => { el.style.animation = 'none'; void el.offsetWidth; el.style.animation = ''; });
  if (Drawer3D) (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => Drawer3D.show());
}
function hideGate(){
  if (gate.hidden) return;
  gate.classList.add('gone');                       /* fades out over the next chapter's title card */
  gateT = setTimeout(() => { gate.hidden = true; gate.classList.remove('through'); Drawer3D && Drawer3D.stop(); }, reduce ? 0 : 520);
}
function enterWing(){
  if (gate.hidden || gate.classList.contains('through') || gate.classList.contains('gone')) return;
  audioInit(); sfx.deal();
  addEvent('investigation_started', 'Enquête ouverte sur « Nombre de fiches, Salle 1 — Médecine et santé humaine »');
  gate.classList.add('through');                    /* the drawer slides out and the camera dips into the cards */
  if (Drawer3D) Drawer3D.open(() => go('case')); else go('case');
}
document.querySelectorAll('.museum-link').forEach(a => {
  if (EMBED){ a.textContent = 'Retour à l’aile I'; a.dataset.key = 'Échap'; a.addEventListener('click', e => { e.preventDefault(); toMuseum('close'); }); }
  else if (RETURN){ a.href = RETURN; a.target = "_blank"; a.rel = "noopener"; }   /* new tab: the investigation stays open */
  else a.addEventListener('click', e => { e.preventDefault(); if (gate.hidden) go('open', {inter:false}); });
});
$('gEnter').onclick = enterWing;
/* click a drawer of the cabinet: Médecine opens the investigation, the other salles open their check */
if (Drawer3D){
  const cv = $('drawer3d'); let down = null;
  const pickable = () => !gate.classList.contains('through') && !gate.classList.contains('gone') && $('musee').hidden;
  cv.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; });
  cv.addEventListener('pointerup', e => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6 || !pickable()) { down = null; return; }
    down = null;
    const n = Drawer3D.pick(e.clientX, e.clientY);
    if (n === 1) enterWing(); else if (n) { museeFrom = $('gMusee'); openMusee(n); }
  });
  cv.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    cv.style.cursor = pickable() && Drawer3D.pick(e.clientX, e.clientY) ? 'pointer' : '';
  });
}
document.addEventListener('keydown', e => {
  if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
  const atGate = !gate.hidden && !gate.classList.contains('gone') && $('musee').hidden;  /* the panel sits on top of the gate */
  if (atGate && e.key === 'Enter' && !/A|BUTTON/.test(document.activeElement?.tagName)){ e.preventDefault(); enterWing(); }
  else if (atGate && e.key === '2') $('oFast').click();
  else if (atGate && e.key === '3') $('gMusee').click();
  else if (e.key === 'm' || e.key === 'M') document.querySelector('.museum-link').click();
});

/* PROOF Nocturne · Scene switching, chapter entries, HUD and log. */
/* ============ scenes ============ */
function closeOverlays(){ $('clue').hidden = true; $('confront').hidden = true; }
function interstitial(name){
  return new Promise(res => {
    const el = $('inter'), [n, title] = CH[name];
    el.querySelector('span').textContent = n; el.querySelector('b').textContent = title;
    el.hidden = false; el.classList.remove('play'); void el.offsetWidth; el.classList.add('play'); sfx.whoosh();
    let over = false; const done = () => { if (over) return; over = true; el.hidden = true; el.onclick = null; res(); };
    el.onclick = done; setTimeout(done, 1500);
  });
}
async function go(name, o = {}){
  token++; const t = token; lineId++; clearInterval(typeIv); stopVoice(); closeOverlays();
  if (name !== 'open') hideGate();   /* chapter I is the corridor overlay; every other chapter leaves it */
  if (o.inter !== false && !reduce && name !== 'open') await interstitial(name);
  if (t !== token) return;
  S.scene = name; S.reached = Math.max(S.reached, SCENES.indexOf(name));
  SCENES.forEach(s => $('sc-' + s).classList.toggle('on', s === name));
  document.body.classList.toggle('dock-on', name === 'room');
  window.scrollTo(0, 0); renderHud();
  if (name === 'room' && typeof fabBot === 'function') setTimeout(() => fabBot('room'), 2600);   /* after the cards are dealt */
  try { await ENTER[name](t); } catch(e){ if (!(e instanceof Cancel)) console.error(e); }
}
const ENTER = {
  async open(){
    showGate();
    $('subline').textContent = '';
  },
  async case(t){
    const d = $('diag'), beats = [...$('beats').children], btn = $('caseGo');
    d.classList.remove('s1','s2','s3'); beats.forEach(b => b.classList.remove('on'));
    btn.className = 'btn ghost';
    $('beat3n').textContent = '?'; $('beat3').textContent = 'À vous de vérifier si chaque fiche soutient ce résultat';
    await sleep(300, t); d.classList.add('s1'); beats[0].classList.add('on'); sfx.deal();
    await say('c1', t);
    d.classList.add('s2'); beats[1].classList.add('on'); sfx.tick();
    await say('c2', t);
    d.classList.add('s3'); beats[2].classList.add('on'); sfx.tick();
    await say('c3', t);
    btn.className = 'btn uv'; btn.focus({preventScroll:true});
  },
  async room(t){
    const F = S.findings;
    $('roomTitle').textContent = F.length ? 'Examinez les fiches' : 'Vérifiez par vous-même';
    $('roomText').textContent = F.length ? "Trois outils, un par type d'erreur. La lampe révèle ce qui manque, la confrontation trouve les doubles, la chronologie trouve ce qui n'est pas à sa place, dans le temps ou dans la certitude." : "PROOF n'a rien signalé. Passez les fiches à la lampe, confrontez-les, rangez-les dans le temps : tout doit tenir.";
    $('roomMeta').textContent = `${S.records.length} fiches · Salle 1 · Médecine et santé humaine`;
    const deal = !S.dealt; S.dealt = true;
    setTool(S.tool, true, deal);
    renderDock();
    if (deal){ for (let i = 0; i < 6; i++) setTimeout(sfx.deal, i * 120); }
    if (!S.told.has(S.tool)){ S.told.add(S.tool); await sleep(deal ? 1200 : 200, t); await say('t_' + S.tool, t); }
  },
  async recon(t){
    const F = S.findings, [lo, hi] = range(), all = ORIGINAL + F.reduce((s,f) => s + f.impact, 0);
    const num = $('rnum'), lab = $('rlab'), ru = $('ruler'), go = $('rGo');
    num.parentElement.classList.remove('fluo'); setOdo(num, ORIGINAL); lab.textContent = 'Le chiffre affiché'; ru.classList.remove('on'); ru.innerHTML = ''; $('rtext').textContent = ''; go.classList.remove('glow');
    $('rtags').innerHTML = F.map(f => `<div class="rtag" data-f="${f.id}"><span>${f.id} · ${f.kind}</span><b>${sgn(f.impact)}</b><em>${esc(f.title)}</em></div>`).join('');
    await sleep(900, t);
    let cur = ORIGINAL;
    for (const f of F){
      $('rtags').querySelector(`[data-f="${f.id}"]`).classList.add('on');
      cur += f.impact; setOdo(num, cur); sfx.tick();
      lab.textContent = f.impact ? `Avec ${f.id} : ${sgn(f.impact)}` : `Avec ${f.id} : 0, le nombre tient, la fiche non`;
      await sleep(1100, t);
    }
    lab.textContent = 'Si vous confirmez tout'; num.parentElement.classList.add('fluo');
    await say(S.ds === 'demo' ? 'r_all' : `Si vous confirmez tout, la salle ne compte plus ${ORIGINAL} fiches, mais ${all}.`, t);
    drawRuler(lo, hi, all); ru.classList.add('on');
    $('rtext').textContent = `Le vrai chiffre est entre ${lo} et ${hi}`;
    await say(S.ds === 'demo' ? 'r_range' : `Selon vos décisions, le vrai chiffre est entre ${lo} et ${hi}. Seule une personne peut trancher.`, t);
    go.classList.add('glow'); go.focus({preventScroll:true});
  },
  async verdict(t){
    const i = S.findings.findIndex(f => f.review.status === 'pending');
    if (i >= 0) S.vi = i;
    renderVerdict();
    if (!S.told.has('verdict')){ S.told.add('verdict'); await say('v_intro', t); }
  },
  async end(t){
    renderEnd();
    const c = compute();
    await sleep(900, t);
    setOdo($('enum'), c.current); if (c.current !== ORIGINAL) sfx.thud();
    const hold = c.status === 'inconclusive';
    if (!hold) setTimeout(sfx.chime, 400);
    await say(!S.findings.length ? 'end_clean' : hold ? 'end_hold' : 'end_ok', t);
  },
};

/* ============ HUD ============ */
function renderHud(){
  const F = S.findings;
  $('chap').innerHTML = SCENES.map((s, i) => {
    const skip = !F.length && (s === 'recon' || s === 'verdict');
    const cls = s === S.scene ? 'now' : i <= S.reached && !skip ? 'done' : '';
    return `<li><button type="button" class="${cls}" data-go="${s}" ${cls ? '' : 'disabled'} ${s === S.scene ? 'aria-current="step"' : ''}><span>${CH[s][0]}</span><em>${CH[s][1]}</em></button></li>`;
  }).join('');
  $('slots').innerHTML = '<span class="lab">Indices</span>' + (F.length ? F.map((f, i) => `<button type="button" class="slot ${f.found ? (f.review.status === 'pending' ? 'found' : f.review.status) : ''}" data-slot="${i}" aria-label="${f.found ? f.id + ', ' + esc(f.title) : 'Indice ' + (i+1) + ' non trouvé'}">${f.found ? (f.review.status === 'pending' ? String(i+1).padStart(2,'0') : {confirmed:'✓', rejected:'✕', needs_info:'?'}[f.review.status]) : '?'}</button>`).join('') : '<span class="meta">aucun</span>');
}
$('chap').addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b && !b.disabled && b.dataset.go !== S.scene) go(b.dataset.go); });
$('slots').addEventListener('click', e => {
  const b = e.target.closest('[data-slot]'); if (!b) return;
  const f = S.findings[+b.dataset.slot]; if (!f.found) { if (S.scene === 'room') hint(); return; }
  if (S.reached >= SCENES.indexOf('verdict')){ S.vi = +b.dataset.slot; if (S.scene === 'verdict') renderVerdict(); else go('verdict', {inter:false}); }
  else if (S.scene === 'room'){ ping(f.record_ids); sayFree(`${f.id} : ${f.title}.`, false); }
});
function renderLog(){
  $('log').innerHTML = S.events.map(e => `<li data-t="${e.type}"><time>${e.at}</time><span class="nd"></span><div>${e.msg}<span class="ty">${e.id} · ${e.type}</span></div></li>`).join('') || '<li><span></span><span></span><span>Rien encore</span></li>';
}
$('bLog').onclick = () => { renderLog(); $('drawer').hidden = false; $('dClose').focus(); };
$('dClose').onclick = () => { $('drawer').hidden = true; };
let museeFrom = null;   /* where focus goes back when the panel closes */
function closeMusee(){ $('musee').hidden = true; if (museeFrom && document.contains(museeFrom)) museeFrom.focus(); museeFrom = null; }
$('mzClose').onclick = closeMusee;
$('bMusee').onclick = e => { museeFrom = e.currentTarget; openMusee(); };
$('gMusee').onclick = e => { museeFrom = e.currentTarget; openMusee(1); };

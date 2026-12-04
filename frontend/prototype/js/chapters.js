/* PROOF Nocturne · Chapters II to VI: diagram, room, reconstruction, verdict, épilogue. */
/* ============ II. diagram ============ */
function buildDiag(){
  let h = `<text class="dl l1" x="20" y="92">${S.records.length} fiches</text><text class="dl l2" x="20" y="330">aucune écartée : toutes comptent</text>`;
  S.records.forEach((r, i) => { const x = 20 + (i % 7) * 40, y = 108 + Math.floor(i / 7) * 34; h += `<rect class="mc ${counts(r) ? '' : 'nc'}" x="${x}" y="${y}" width="32" height="24" rx="3" style="transition-delay:${i * 30}ms"/>`; });
  h += `<text class="dl l3" x="20" y="232">À vous de vérifier</text>`;
  h += `<path class="draw" d="M300 150 H372"/><g class="rn"><rect x="376" y="118" width="128" height="64" rx="8"/><text class="t1" x="390" y="142">Règle</text><text class="t2" x="390" y="164">chaque fiche, 1 fois</text></g>`;
  h += `<path class="draw" d="M504 150 H540" style="transition-delay:.9s"/><g class="res"><text class="n" x="590" y="182" text-anchor="middle">${ORIGINAL}</text><text class="u" x="590" y="204" text-anchor="middle">fiches</text></g>`;
  $('diag').innerHTML = h;
}

/* ============ III. the room ============ */
const card = id => $('cards').querySelector(`.card[data-id="${id}"]`);
function buildCards(){
  $('cards').innerHTML = S.records.map(r => {
    const f = r.f, miss = [];
    if (!f.date) miss.push('date'); if (!f.niveau) miss.push('niveau'); if (f.niveau === VERIFIED && !f.sources.length) miss.push('source');
    const uv = miss.length ? miss.map((m, i) => `<span class="uvm bad" style="left:${10 + i * 22}%;top:${26 + i * 30}%">${m} ?</span>`).join('') : '<span class="uvm good">complète</span>';
    const st = SHORT[f.niveau] || 'sans niveau', src = f.sources.length ? `${f.sources.length} source${f.sources.length > 1 ? 's' : ''}` : 'sans source';
    return `<div class="card" data-id="${r.id}" tabindex="0" role="button" aria-label="${r.id}, ${esc(f.titre)}, ${f.date || 'sans date'}, ${esc(f.niveau || 'sans niveau')}, ${src}">
      <div class="c-top"><span class="c-id">${r.id}</span><span class="c-st">${esc(st)}</span></div>
      <div class="c-ti">${esc(f.titre)}</div>
      <div class="c-bot"><span class="c-yr">${yLabel(f.date)}</span><span class="c-src">${src}</span><span class="c-vit">${esc(st)}</span></div>
      <div class="uv-reveal"><div class="uvt"></div>${uv}</div>
      <span class="c-flag"></span><span class="c-stamp"></span></div>`;
  }).join('');
  updateCards();
  if (typeof vnSync === 'function'){ vnSync(); vnSeen.forEach(vnPin); }   /* Vera's seals stay on the cards (veranotes.js); another dataset starts a fresh notebook */
}
function updateCards(){
  const c = compute();
  S.records.forEach(r => {
    const el = card(r.id), fs = found().filter(f => f.record_ids.includes(r.id));
    const open = fs.find(f => f.review.status === 'pending' || f.review.status === 'needs_info');
    const dec = S.findings.find(f => f.found && f.target === r.id && f.review.status !== 'pending');
    el.classList.toggle('out', !c.isC(r));
    el.classList.toggle('found', !!open);
    el.querySelector('.c-flag').textContent = open ? open.id : '';
    el.classList.toggle('decided', !!dec);
    el.querySelector('.c-stamp').textContent = dec ? {confirmed:'Confirmé', rejected:'Rejeté', needs_info:'En attente'}[dec.review.status] : '';
    el.classList.toggle('sel', S.cmpA === r.id);
  });
}
function ping(ids){ ids.forEach(id => { const el = card(id); if (!el) return; el.classList.remove('ping'); void el.offsetWidth; el.classList.add('ping'); setTimeout(() => el.classList.remove('ping'), 3000); }); }
function layoutGrid(){
  const W = $('tablewrap').clientWidth, cols = W >= 620 ? 7 : 3, gap = W >= 1000 ? 18 : 10;
  const cw = Math.min(178, (W - gap * (cols - 1)) / cols), ch = Math.max(96, Math.round(cw * .66));
  const ox = (W - (cols * cw + gap * (cols - 1))) / 2, pos = {};
  S.records.forEach((r, i) => { pos[r.id] = [ox + (i % cols) * (cw + gap), 12 + Math.floor(i / cols) * (ch + gap), cw, ch, ((i * 37) % 7 - 3) * .55]; });
  return {pos, W, H: 24 + Math.ceil(S.records.length / cols) * (ch + gap), deco:'', mini:false, compact: cw < 136};
}
function layoutChrono(){
  const W = Math.max($('tablewrap').clientWidth, 860), w = 98, h = 54, padL = 132, padR = 16;
  const x0 = padL + w + 28, x1 = W - padR - w / 2;
  const X = y => x0 + (y - 2000) / 56 * (x1 - x0);
  const lanes = [[PAST,'Établi','fait · techno · recherche'],[FUTURE,'Imaginé','projection · scénario'],[[''],'Sans niveau','à compléter']];
  /* a fiche sits at its last dated step; a span like 2026–2036 sits in its middle */
  const at = d => { const y = years(d); return !y.length ? null : d.includes('·') ? y[y.length - 1] : (y[0] + y[y.length - 1]) / 2; };
  const pos = {}; let top = 64, deco = '';
  lanes.forEach(([ks, a, b]) => {
    const items = S.records.filter(r => ks.includes(r.f.niveau || '')).map(r => ({r, x: at(r.f.date) ? X(at(r.f.date)) - w / 2 : padL})).sort((p, q) => p.x - q.x);
    if (!items.length && a === 'Sans niveau') return;
    const ends = [];
    items.forEach(it => { let j = ends.findIndex(e => e <= it.x - 6); if (j < 0){ j = ends.length; ends.push(0); } ends[j] = it.x + w; pos[it.r.id] = [it.x, top + j * (h + 8), w, h, 0]; });
    const lh = Math.max(1, ends.length) * (h + 8);
    deco += `<div class="ln" style="top:${top - 8}px;height:${lh + 8}px"></div><div class="lnl" style="top:${top + 4}px"><b>${a}</b><span>${b}</span></div>`;
    top += lh + 24;
  });
  const axis = top + 4, wall = X(2046.5), p0 = X(2005.5), now = X(2026);
  deco += `<div class="period" style="left:${p0}px;width:${wall - p0}px;top:28px;height:${axis - 28}px"></div>
    <div class="outz" style="left:${wall}px;top:28px;height:${axis - 28}px"></div>
    <div class="tlab" style="left:${p0 + 8}px;top:8px;color:var(--uv)">Période du musée · 2006 → 2046</div>
    <div class="tlab" style="left:${wall + 8}px;top:8px;color:var(--fluo)">Hors période</div>
    <div class="tlab" style="left:${padL}px;top:40px;color:var(--muted)">Sans date</div>
    <div class="nowl" style="left:${now}px;top:28px;height:${axis - 28}px"></div>
    <div class="tlab" style="left:${now + 8}px;top:40px;color:var(--muted)">2026 · fin du documenté</div>
    <div class="axis" style="left:${padL}px;right:0;top:${axis}px"></div>`;
  [2006, 2016, 2026, 2036, 2046].forEach(y => { deco += `<div class="tick" style="left:${X(y)}px;top:${axis + 12}px">${y}</div>`; });
  return {pos, W, H: axis + 44, deco, mini:true, compact:false};
}
function applyLayout(L, deal){
  const tb = $('table'); tb.style.height = L.H + 'px'; tb.style.width = L.W + 'px'; $('tl').innerHTML = L.deco; S.pos = L.pos;
  S.records.forEach((r, i) => {
    const el = card(r.id), [x, y, w, h, rot] = L.pos[r.id];
    el.classList.toggle('mini', L.mini); el.classList.toggle('compact', L.compact);
    if (deal){ el.style.transition = 'none'; el.style.width = w + 'px'; el.style.height = h + 'px'; el.style.transform = `translate(${L.W / 2 - w / 2}px,${L.H + 260}px) rotate(${(i % 2 ? 1 : -1) * 18}deg)`; }
  });
  if (deal) void tb.offsetWidth;
  S.records.forEach((r, i) => {
    const el = card(r.id), [x, y, w, h, rot] = L.pos[r.id];
    el.style.transition = ''; el.style.transitionDelay = deal ? (i * 45) + 'ms' : '0ms';
    el.style.width = w + 'px'; el.style.height = h + 'px'; el.style.transform = `translate(${x}px,${y}px) rotate(${rot}deg)`;
  });
  if (deal) setTimeout(() => S.records.forEach(r => card(r.id).style.transitionDelay = '0ms'), 2000);
  if (S.tool === 'lamp'){ const [x, y, w, h] = L.pos[S.records[Math.floor(S.records.length / 2)].id]; lampAt(x + w / 2, y + h / 2); }
}
function layoutRoom(deal){ applyLayout(S.tool === 'chrono' ? layoutChrono() : layoutGrid(), deal); }
function setTool(t, silent, deal){
  S.tool = t; S.cmpA = null;
  const tb = $('table'); ['lamp','compare','chrono'].forEach(k => tb.classList.toggle(k, k === t));
  layoutRoom(deal); updateCards(); renderDock();
  if (!silent){ sfx.tick(); if (!S.told.has(t)){ S.told.add(t); sayFree('t_' + t); } }
}
function renderDock(){
  const F = S.findings;
  $('tools').innerHTML = TOOLS.map(([k, lab, icn]) => {
    const fs = F.filter(f => f.tool === k), n = fs.filter(f => f.found).length;
    return `<button type="button" class="tool" data-tool="${k}" aria-pressed="${S.tool === k}">${ic(icn, 18)}${lab}${fs.length ? `<b class="${n === fs.length ? 'all' : ''}">${n}/${fs.length}</b>` : ''}</button>`;
  }).join('');
  const all = F.length && F.every(f => f.found);
  $('dact').innerHTML = !F.length ? `<button class="btn uv" type="button" data-a="closeclean">Clore la vérification</button>`
    : all ? `<button class="btn uv glow" type="button" data-a="recon">Reconstituer le chiffre${ic('arrow')}</button>`
    : `<button class="btn ghost" type="button" data-a="hint">${ic('bulb')}Un indice</button><button class="btn ghost" type="button" data-a="reveal">${ic('eye')}Révéler le reste</button>`;
}
$('tools').addEventListener('click', e => { const b = e.target.closest('[data-tool]'); if (b && b.dataset.tool !== S.tool) setTool(b.dataset.tool); });
$('dact').addEventListener('click', e => {
  const a = e.target.closest('[data-a]')?.dataset.a;
  if (a === 'hint') hint(); else if (a === 'reveal') reveal(); else if (a === 'recon') go('recon');
  else if (a === 'closeclean'){ S.closed = true; addEvent('case_closed', 'Vérification close : aucun point signalé, contrôles confirmés par le visiteur'); toMuseum('result'); go('end'); }
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape'){ if (!$('musee').hidden) closeMusee(); else if (!$('confront').hidden) closeConfront(); else if (!$('drawer').hidden) $('drawer').hidden = true; else if (!$('clue').hidden) $('clue').click(); else if (EMBED) toMuseum('close'); return; }
  if (S.scene !== 'room' || !$('musee').hidden || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
  const t = {'1':'lamp','2':'compare','3':'chrono'}[e.key]; if (t && t !== S.tool) setTool(t);
});

/* lamp */
let raf = 0, lampP = null, lampDown = null;
function lampAt(px, py){
  const tb = $('table'); tb.style.setProperty('--fx', px + 'px'); tb.style.setProperty('--fy', py + 'px');
  S.records.forEach(r => { const p = S.pos[r.id]; if (!p) return; const el = card(r.id); el.style.setProperty('--lx', (px - p[0]) + 'px'); el.style.setProperty('--ly', (py - p[1]) + 'px'); });
}
const tbEl = $('table');
function relP(e){ const b = tbEl.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; }
tbEl.addEventListener('pointermove', e => {
  if (S.tool === 'lamp'){ lampP = relP(e); if (!raf) raf = requestAnimationFrame(() => { raf = 0; lampAt(...lampP); }); }
  const d = S.drag; if (!d) return;
  const dx = e.clientX - d.sx, dy = e.clientY - d.sy;
  if (!d.moved && Math.hypot(dx, dy) > 6){ d.moved = true; d.el.classList.add('lift'); }
  if (d.moved){
    const [x, y] = S.pos[d.id]; d.el.style.transform = `translate(${x + dx}px,${y + dy}px) rotate(0deg) scale(1.06)`;
    const tgt = document.elementsFromPoint(e.clientX, e.clientY).find(n => n.classList && n.classList.contains('card') && n !== d.el);
    $('cards').querySelectorAll('.card.drop').forEach(n => n.classList.remove('drop')); if (tgt) tgt.classList.add('drop');
    d.tgt = tgt ? tgt.dataset.id : null;
  }
});
tbEl.addEventListener('pointerdown', e => {
  if (S.tool === 'lamp'){ lampDown = [e.clientX, e.clientY]; if (e.pointerType !== 'mouse') lampAt(...relP(e)); }
  if (S.tool !== 'compare') return;
  const el = e.target.closest('.card'); if (!el) return;
  S.drag = {id:el.dataset.id, el, sx:e.clientX, sy:e.clientY, moved:false, tgt:null};
  el.setPointerCapture(e.pointerId); e.preventDefault();
});
const endDrag = e => {
  const d = S.drag; if (!d) return; S.drag = null;
  d.el.classList.remove('lift'); $('cards').querySelectorAll('.card.drop').forEach(n => n.classList.remove('drop'));
  const [x, y, w, h, rot] = S.pos[d.id]; d.el.style.transform = `translate(${x}px,${y}px) rotate(${rot}deg)`;
  if (d.moved){ if (d.tgt && e.type === 'pointerup'){ S.cmpA = null; updateCards(); compare(d.id, d.tgt); } }
  else if (e.type === 'pointerup'){ compareClick(d.id); vnTap(d.id); }
};
tbEl.addEventListener('pointerup', endDrag); tbEl.addEventListener('pointercancel', endDrag);
tbEl.addEventListener('click', e => { if (S.tool === 'compare') return;
  if (S.tool === 'lamp' && lampDown && Math.hypot(e.clientX - lampDown[0], e.clientY - lampDown[1]) > 12) return; const el = e.target.closest('.card'); if (el){ cardClick(el.dataset.id); vnTap(el.dataset.id); } });
tbEl.addEventListener('keydown', e => {
  if (e.key !== 'Enter' && e.key !== ' ') return; const el = e.target.closest('.card'); if (!el) return; e.preventDefault();
  if (S.tool === 'lamp'){ const p = S.pos[el.dataset.id]; lampAt(p[0] + p[2] / 2, p[1] + p[3] / 2); }
  S.tool === 'compare' ? compareClick(el.dataset.id) : cardClick(el.dataset.id);
  vnTap(el.dataset.id);
});

function cardClick(id){
  const r = rec(id); sfx.tick();
  if (S.tool === 'lamp'){
    const f = S.findings.find(f => f.type === 'missing_value' && f.record_ids.includes(id));
    if (f) return collect(f, 'vous');
    sayFree(`${id} · rien sous la lampe. ${r.f.sources.length ? 'Date, niveau et sources sont là.' : `Date et niveau sont là. Une fiche « ${SHORT[r.f.niveau]} » n'exige pas de source.`}`, false); return;
  }
  if (S.tool === 'chrono'){
    const f = S.findings.find(f => f.type === 'inconsistent' && f.record_ids.includes(id));
    if (f) return collect(f, 'vous');
    if (!r.f.date){ sayFree(`${id} n'a pas de date. C'est un manque, pas une incohérence : essayez la lampe.`, false); return; }
    sayFree(`${id} · ${r.f.date}, ${SHORT[r.f.niveau] || 'sans niveau'}. À sa place.`, false);
  }
}
function compareClick(id){
  sfx.tick();
  if (!S.cmpA){ S.cmpA = id; updateCards(); sayFree(`${id} en main. Touchez une seconde fiche, ou glissez-la sur une autre.`, false); return; }
  if (S.cmpA === id){ S.cmpA = null; updateCards(); return; }
  const a = S.cmpA; S.cmpA = null; updateCards(); compare(a, id);
}
const LAB = {titre:'Titre', date:'Date', niveau:'Certitude', periode:'Section', sources:'Sources'};
const KEYS = ['titre','date','niveau','periode','sources'];
const cut = s => s.length > 70 ? s.slice(0, 68) + '…' : s;
const val = (k, v) => Array.isArray(v) ? (v.length ? v.map(x => esc(cut(x))).join('<br>') : '<em class="void">aucune</em>') : v ? esc(v) : '<em class="void">vide</em>';
let afterConfront = null;
function compare(a, b){
  const ra = rec(a), rb = rec(b);
  const f = S.findings.find(f => f.type === 'duplicate' && f.record_ids.includes(a) && f.record_ids.includes(b));
  const words = shared(ra, rb), kind = f ? 'dup' : words.length ? 'look' : 'none';
  addEvent('comparison', `Confrontation ${a} / ${b} : ${kind === 'dup' ? 'même innovation probable' : kind === 'look' ? 'titres proches, innovations distinctes' : 'aucun point commun'}`);
  const rows = KEYS.map((k, i) => {
    const same = k === 'titre' ? norm(ra.f.titre) === norm(rb.f.titre) : k === 'sources' ? ra.f.sources.length > 0 && JSON.stringify(ra.f.sources) === JSON.stringify(rb.f.sources) : (ra.f[k] && ra.f[k] === rb.f[k]);
    const d = `style="animation-delay:${i * 80}ms"`;
    return `<div class="k">${LAB[k]}</div><div class="a ${same ? 'same' : ''}" ${d}>${val(k, ra.f[k])}</div><div class="eq ${same ? 'same' : ''}">${same ? '=' : '≠'}</div><div class="b ${same ? 'same' : ''}" ${d}>${val(k, rb.f[k])}</div>`;
  }).join('');
  const head = kind === 'dup' ? 'Même innovation, publiée deux fois' : kind === 'look' ? 'Proches, mais différentes' : 'Rien en commun';
  const note = kind === 'dup' ? "Titre identique à la ponctuation près, mêmes dates, mêmes sources. C'est un indice, pas une preuve : une personne devra trancher."
    : kind === 'look' ? `Un mot rare en commun (« ${words.join(' », « ')} »), mais d'autres dates. Similaire ne veut pas dire doublon.`
    : 'Deux innovations sans lien. Essayez des fiches dont les titres se ressemblent.';
  const o = $('confront');
  o.innerHTML = `<div class="cf"><div class="eyebrow">Confrontation · ${a} / ${b}</div><h2 class="h2 ${kind === 'dup' ? 'dup' : ''}">${head}</h2>
    <div class="cfg"><div class="k"></div><div class="a hd">${a}</div><div class="eq"></div><div class="b hd">${b}</div>${rows}</div>
    <p>${note}</p><div class="acts"><button class="btn ${kind === 'dup' ? 'uv' : ''}" type="button" id="cfClose">${kind === 'dup' ? 'Relever l\'indice' : 'Retour à la table'}</button></div></div>`;
  o.hidden = false; o.scrollTop = 0; $('cfClose').onclick = closeConfront; $('cfClose').focus({preventScroll:true});
  sfx.whoosh();
  afterConfront = (f && !f.found) ? () => collect(f, 'vous') : null;
  if (kind === 'look') sayFree('c_look'); else if (kind === 'dup' && f && f.found) sayFree('Ces deux fiches sont déjà relevées.', false);
}
function closeConfront(){ $('confront').hidden = true; const fn = afterConfront; afterConfront = null; if (fn) fn(); }

/* clues */
function clueBanner(html, t){
  return new Promise(res => {
    const el = $('clue'); el.innerHTML = html; el.hidden = false; el.style.animation = 'none'; void el.offsetWidth; el.style.animation = '';
    let over = false, timer;
    const done = () => { if (over) return; over = true; clearTimeout(timer); el.hidden = true; el.onclick = null; res(); };
    const scheduleClose = () => { clearTimeout(timer); timer = setTimeout(done, reduce ? 2500 : 4200); };
    el.onclick = e => {
      const details = e.target.closest('details');
      if (details){ clearTimeout(timer); return; }
      done();
    };
    el.querySelector('details')?.addEventListener('toggle', e => {
      if (e.currentTarget.open) clearTimeout(timer);
      else scheduleClose();
    });
    scheduleClose();
  });
}
async function collect(f, by){
  if (f.found){ ping(f.record_ids); return; }
  f.found = true; f.by = by;
  addEvent('clue_found', `${f.id} relevé par ${by === 'vous' ? 'le visiteur' : 'PROOF'} avec ${TOOLNAME[f.tool]} : ${esc(f.title)}`);
  sfx.hit(); updateCards(); renderHud(); renderDock(); ping(f.record_ids);
  const slot = $('slots').querySelector(`[data-slot="${S.findings.indexOf(f)}"]`); if (slot){ slot.classList.add('pop'); }
  const n = S.findings.indexOf(f) + 1, N = S.findings.length;
  sayFree(f.line);
  const impact = f.impact ? `${sgn(f.impact)} fiche si confirmé` : '0 fiche · le nombre ne change pas';
  await clueBanner(`<div class="in"><div class="n">${String(n).padStart(2,'0')}<small> / ${String(N).padStart(2,'0')}</small></div><div><div class="k">Indice relevé · ${f.kind} · ${f.id}</div><h3>${esc(f.title)}</h3><div class="facts"><span>Fiches · ${f.record_ids.join(' · ')}</span><span>${impact}</span></div><details><summary>Pourquoi ?</summary><p>${esc(f.explanation)}</p><p><b>Pourquoi c'est important.</b> ${esc(f.why)}</p></details><div class="go">Toucher hors du détail pour revenir à la table</div></div></div>`);
  if (S.findings.every(x => x.found)) allFound();
}
function allFound(){ renderDock(); sayFree('all_found'); }
async function reveal(){
  const rest = S.findings.filter(f => !f.found); if (!rest.length) return;
  rest.forEach(f => { f.found = true; f.by = 'PROOF'; addEvent('clue_found', `${f.id} relevé par PROOF : ${esc(f.title)}`); });
  sfx.hit(); updateCards(); renderHud(); renderDock(); ping(rest.flatMap(f => f.record_ids)); sayFree('reveal');
  await clueBanner(`<div class="in"><div class="n">${String(rest.length).padStart(2,'0')}</div><div><div class="k">Révélés par PROOF</div><h3>${rest.length} indice${rest.length > 1 ? 's' : ''} de plus</h3><div class="facts"><span>Chaque indice sera examiné dans le verdict</span></div><div class="go">Toucher pour continuer</div></div></div>`);
  allFound();
}
function hint(){
  const f = S.findings.find(x => !x.found); if (!f) return;
  if (S.tool !== f.tool) setTool(f.tool, true);
  sayFree('h_' + f.type);
  const ids = f.type === 'duplicate' ? [f.record_ids[0]] : f.record_ids; ping(ids);
  if (S.tool === 'lamp'){ const p = S.pos[ids[0]]; lampAt(p[0] + p[2] / 2 + 120, p[1] + p[3] / 2); }
}

/* ============ IV. ruler ============ */
function drawRuler(lo, hi, all){
  const a = lo - 1, b = hi + 1, X = v => 40 + (v - a) / (b - a) * 560;
  let h = `<line class="ru-base" x1="40" x2="600" y1="70" y2="70"/>`;
  for (let v = a; v <= b; v++) h += `<line class="ru-base" x1="${X(v)}" x2="${X(v)}" y1="66" y2="74"/><text class="ru-t" x="${X(v)}" y="96" text-anchor="middle">${v}</text>`;
  h += `<rect class="ru-br" x="${X(lo)}" y="40" width="${X(hi) - X(lo)}" height="14" rx="3"/><text class="ru-bl" x="${(X(lo) + X(hi)) / 2}" y="32" text-anchor="middle">Fourchette possible</text>`;
  h += `<path class="ru-m" d="M${X(ORIGINAL)} 62 l-6 -8 h12 z"/><text class="ru-ml" x="${X(ORIGINAL)}" y="116" text-anchor="middle">AFFICHÉ</text>`;
  h += `<circle class="ru-m2" cx="${X(all)}" cy="70" r="6"/><text class="ru-ml2" x="${X(all)}" y="116" text-anchor="middle">TOUT CONFIRMÉ</text>`;
  $('ruler').innerHTML = h; $('ruler').setAttribute('aria-label', `Affiché ${ORIGINAL}, tout confirmé ${all}, fourchette ${lo} à ${hi}`);
}

/* ============ V. verdict ============ */
const DEC = {confirmed:'Confirmer', rejected:'Rejeter', needs_info:"Besoin d'infos"};
const DONE = {confirmed:'Confirmé', rejected:'Rejeté', needs_info:"En attente d'infos", pending:'À juger'};
function evCard(r, f){
  return `<div class="evc"><div class="h"><span>${r.id}</span><span>fiche de la salle</span></div>${KEYS.map(k => `<div class="row ${f.hot.includes(k) ? 'hot' : ''}"><span class="k">${LAB[k]}</span><span>${val(k, r.f[k])}</span></div>`).join('')}</div>`;
}
function renderVerdict(){
  const F = S.findings; if (!F.length) return;
  const f = F[S.vi], st = f.review.status, n = S.vi + 1;
  $('vtabs').innerHTML = F.map((x, i) => `<button type="button" class="vtab ${i === S.vi ? 'on' : ''} ${x.review.status}" data-vi="${i}"><b>${x.id}</b><span>${DONE[x.review.status]}</span></button>`).join('');
  const recs = f.record_ids.map(rec);
  const ev = `<div class="evi" id="evi">${recs.length > 1 ? `<div class="evpair">${recs.map(r => evCard(r, f)).join('')}</div>` : evCard(recs[0], f)}${st !== 'pending' && !f.editing ? `<div class="bigst" style="animation:none">${DONE[st]}</div>` : ''}</div>`;
  const impact = `<div class="impact"><b>${sgn(f.impact)}</b><span>${f.impact ? 'fiche si vous confirmez' : 'fiche si vous confirmez · le nombre tient, mais cette fiche doit corriger sa certitude ou ses sources'}</span></div>`;
  let form;
  if (st !== 'pending' && !f.editing){
    form = `<div class="decided"><div class="st">${DONE[st]}</div><p><b>${esc(f.review.reviewer)}</b> · ${esc(f.review.reason)}</p><div><button class="btn ghost" type="button" id="vEdit">Changer la décision</button></div><span class="meta">L'ancienne décision reste au registre</span></div>`;
  } else {
    form = `<div class="opts" role="group" aria-label="Votre verdict sur ${f.id}">${Object.keys(DEC).map(k => `<button type="button" aria-pressed="false" data-d="${k}">${DEC[k]}</button>`).join('')}</div>
      <div class="sugg" id="vSugg"></div>
      <div class="fld"><label for="why">Justification du verdict</label><textarea id="why" rows="2" aria-describedby="whyHelp" placeholder="Une phrase avec les éléments qui soutiennent votre choix">${esc(f.review.reason || '')}</textarea><small class="field-help" id="whyHelp">Expliquez ce que les fiches montrent, ou ce qu'il faut encore vérifier.</small></div>
      <div class="fld"><label for="who">Personne qui rend le verdict</label><input class="inp" id="who" value="${esc(f.review.reviewer || S.reviewer)}" placeholder="Votre nom ou votre rôle" autocomplete="name"></div>
      <div class="err" id="vErr" role="alert"></div>
      <button class="hold" type="button" id="vHold"><span class="fill"></span><span>Maintenir pour apposer le tampon</span></button>`;
  }
  const g = $('vgrid'); g.classList.remove('enter'); void g.offsetWidth; g.classList.add('enter');
  g.innerHTML = `${ev}<div class="vp"><div class="eyebrow" style="color:var(--fluo)">Indice ${n} sur ${F.length} · ${f.kind} · relevé par ${f.by}</div><h2 class="h2">${esc(f.title)}</h2>
    <p>${esc(f.explanation)}</p><p><b>Pourquoi c'est important.</b> ${esc(f.why)}</p>
    ${f.cleared.length ? `<p><b>Écartée${f.cleared.length > 1 ? 's' : ''} :</b> ${f.cleared.map(r => r.id).join(', ')}, titre proche mais autres dates : une autre innovation.</p>` : ''}
    ${impact}${form}</div>`;
  wireVerdict(f);
}
$('vtabs').addEventListener('click', e => { const b = e.target.closest('[data-vi]'); if (b){ S.vi = +b.dataset.vi; sfx.tick(); renderVerdict(); } });
function wireVerdict(f){
  const edit = $('vEdit'); if (edit){ edit.onclick = () => { f.editing = true; renderVerdict(); }; return; }
  let pick = null, tm = null;
  const ta = $('why'), err = $('vErr'), hb = $('vHold');
  $('who').oninput = e => S.reviewer = e.target.value;
  $('vgrid').querySelectorAll('[data-d]').forEach(b => b.onclick = () => {
    pick = b.dataset.d; sfx.tick(); err.textContent = '';
    $('vgrid').querySelectorAll('[data-d]').forEach(x => x.setAttribute('aria-pressed', x === b));
    $('vSugg').innerHTML = `<span class="meta">Suggestions de justification</span>${f.sugg[pick].map(s => `<button type="button">${esc(s)}</button>`).join('')}`;
    $('vSugg').querySelectorAll('button').forEach(s => s.onclick = () => { ta.value = s.textContent; err.textContent = ''; sfx.tick(); });
  });
  const start = () => {
    if (!pick){ err.textContent = 'Choisissez un verdict'; sfx.buzz(); return; }
    if (ta.value.trim().length < 4){ err.textContent = 'Ajoutez une justification pour expliquer votre choix'; ta.focus(); sfx.buzz(); return; }
    if (!$('who').value.trim()){ err.textContent = 'Indiquez qui rend ce verdict'; $('who').focus(); sfx.buzz(); return; }
    S.reviewer = $('who').value.trim();
    hb.classList.add('holding'); sfx.tick();
    tm = setTimeout(() => { tm = null; hb.classList.remove('holding'); decide(f, pick, ta.value.trim()); }, reduce ? 10 : 800);
  };
  const cancel = () => { if (tm){ clearTimeout(tm); tm = null; } hb.classList.remove('holding'); };
  hb.addEventListener('pointerdown', e => { e.preventDefault(); audioInit(); start(); });
  hb.addEventListener('pointerup', cancel); hb.addEventListener('pointerleave', cancel); hb.addEventListener('pointercancel', cancel);
  hb.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && !e.repeat){ e.preventDefault(); start(); } });
  hb.addEventListener('keyup', e => { if (e.key === 'Enter' || e.key === ' ') cancel(); });
}
function decide(f, status, reason){
  const before = compute().current, t = token;
  f.review = {status, reason, reviewer: S.reviewer.trim()}; f.editing = false;
  addEvent('finding_reviewed', `${f.id} ${DONE[status].toLowerCase()} par ${esc(f.review.reviewer)} : ${esc(reason)}`);
  const c = compute();
  if (c.current !== before) addEvent('result_recalculated', `Nombre de fiches recalculé : ${before} → ${c.current}. Valeur d'origine ${ORIGINAL} conservée`);
  renderVerdict(); updateCards(); renderHud();
  const st = $('evi').querySelector('.bigst'); if (st) st.style.animation = '';
  sfx.thud(); sayFree('r_' + status);
  setTimeout(() => {
    if (t !== token) return;
    const next = S.findings.findIndex(x => x.review.status === 'pending');
    if (next >= 0){ S.vi = next; renderVerdict(); }
    else if (!S.closed){
      S.closed = true;
      addEvent('case_closed', compute().status === 'inconclusive' ? 'Dossier en suspens : des informations manquent' : 'Dossier clos');
      toMuseum('result');
      go('end');
    }
  }, 1900);
}

/* ============ VI. épilogue ============ */
function renderEnd(){
  const c = compute(), F = S.findings, me = F.filter(f => f.by === 'vous').length, hold = c.status === 'inconclusive';
  const conf = F.filter(f => f.review.status === 'confirmed'), errs = conf.filter(f => f.impact).length, badges = conf.length - errs;
  const badgeText = badges ? ` ${badges} fiche${badges > 1 ? 's gardent leur' : ' garde sa'} place, mais ${badges > 1 ? 'doivent' : 'doit'} corriger sa certitude ou ses sources.` : '';
  const head = !F.length ? 'Aucun écart détecté' : hold ? 'Le chiffre reste en suspens' : c.current === ORIGINAL ? `${ORIGINAL} fiches, confirmé` : `La salle compte ${c.current} fiches`;
  const text = !F.length ? "PROOF n'a signalé aucun problème dans les données examinées et votre vérification le confirme. Le résultat peut être marqué comme vérifié par les contrôles."
    : hold ? "Des informations manquent. Le chiffre reste affiché, sans sceau vérifié, jusqu'à la réponse du conservateur."
    : errs ? `Le chiffre affiché était faussé par ${errs} erreur${errs > 1 ? 's' : ''} de données. Le nouveau chiffre est affiché ; l'ancien reste au registre, avec chaque décision qui l'a changé.${badgeText}`
    : badges ? `Le nombre tient.${badgeText}`
    : 'Aucune erreur confirmée. Le chiffre est maintenu, et vos raisons sont consignées.';
  const caseStatus = hold ? 'En attente d’informations'
    : F.length ? 'Verdict humain consigné · contrôles terminés' : 'Aucune anomalie détectée par les contrôles';
  const decisionSummary = F.map(f => `<li><div class="case-decision-head"><b>${esc(f.title)}</b><span>${DONE[f.review.status]}</span></div><p>${esc(f.review.reason)}</p><small>${esc(f.review.reviewer)} · fiches ${f.record_ids.map(esc).join(', ')}</small></li>`).join('');
  $('endBox').innerHTML = `<div class="eyebrow">VI · Épilogue · Salle 1 — Médecine et santé humaine</div>
    <div class="endnums"><div class="end-value"><span class="label">Valeur affichée</span><span class="number ${c.current !== ORIGINAL ? 'old' : ''}">${ORIGINAL}</span></div>${c.current !== ORIGINAL ? ic('arrow', 40) : ''}<div class="end-value"><span class="label">Après vos verdicts</span><span class="number odo" id="enum"></span></div></div>
    <div class="case-status">${caseStatus}</div>
    <h2 class="endh">${head}</h2><p class="endp">${text}</p>
    ${F.length ? `<div class="score"><div><b>${me}<span style="font-size:20px;color:var(--muted)"> / ${F.length}</span></b><span>indices trouvés par vous</span></div><div><b>${F.length}<span style="font-size:20px;color:var(--muted)"> / ${F.length}</span></b><span>signalés par PROOF</span></div><div><b>${F.filter(f => f.review.status !== 'pending').length}</b><span>verdicts signés</span></div></div>` : ''}
    ${F.length ? `<section class="casefile" aria-label="Résumé des décisions"><h3>Vos décisions et leurs justifications</h3><ol class="case-decisions">${decisionSummary}</ol></section>` : ''}
    <div class="acts" style="justify-content:center">${EMBED ? '<button class="btn uv" type="button" id="eBack">Retourner dans l’aile I</button>' : ''}<button class="btn ${EMBED ? 'ghost' : 'uv'}" type="button" id="eReplay" >${ic('replay')}Rejouer l'affaire</button>${F.length ? '<button class="btn ghost" type="button" id="eVerdicts">Revoir les verdicts</button>' : ''}<button class="btn ghost" type="button" id="eData">Essayer ${S.ds === 'demo' ? 'les fiches réelles' : 'la salle à anomalies'}</button><button class="btn ghost" type="button" id="eMusee">Les six salles du musée</button></div>
    <div class="credits"><div class="ct">Générique · le registre de l'affaire</div><ol>${S.events.map((e, i) => `<li style="animation-delay:${1.6 + i * .22}s"><span>${e.at} · ${e.type}</span><b>${e.msg}</b></li>`).join('')}</ol></div>`;
  setOdo($('enum'), ORIGINAL);
  $('eReplay').onclick = restart;
  if ($('eBack')) $('eBack').onclick = () => toMuseum('close');
  if ($('eVerdicts')) $('eVerdicts').onclick = () => { S.vi = 0; go('verdict', {inter:false}); };
  $('eData').onclick = () => { $('ds').value = S.ds === 'demo' ? 'clean' : 'demo'; restart(); };
  $('eMusee').onclick = () => openMusee(1);
}

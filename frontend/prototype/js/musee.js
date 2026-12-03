/* PROOF Nocturne · The whole museum: the same rules on every salle, and its panel. */
/* ============ the whole museum: the same rules on the real fiches of every salle ============ */
const toRecs = rows => rows.map(([id, titre, date, niveau, periode, sources]) => ({id, f:{titre, date, niveau, periode, sources:[...sources]}}));
function checkSalle(s){
  const rows = s.numero === 1 ? BASE : OTHER.filter(r => r[0].startsWith(s.prefixe + '-'));
  const recs = toRecs(rows), found = detect(recs, rareOf(rows.map(r => r[1])));
  const n = recs.filter(counts).length, facts = recs.filter(r => r.f.niveau === VERIFIED).length;
  const hit = line => new Set(found.filter(f => f.line === line).flatMap(f => f.record_ids)).size;  /* fiches caught by a rule */
  return {s, n, found, ok:!found.length && n === s.nombre_fiches, checks:[
    ['Titre, date et niveau de certitude renseignés', n - hit('c_missing'), n],
    ['Une seule fiche par innovation (titre et années)', n - hit('c_dup'), n],
    [`Datée dans la période du musée (${PERIOD[0]}–${PERIOD[1]})`, n - hit('c_year'), n],
    ['Niveau de certitude permis pour sa période', n - hit('c_level'), n],
    ['« Fait historique vérifié » avec au moins une source', facts - hit('c_source'), facts],
  ]};
}
const MUSEE = SALLES.map(checkSalle);
let museeOpen = 1;
function renderMusee(){
  const fiches = MUSEE.reduce((a, m) => a + m.n, 0), exact = MUSEE.filter(m => m.n === m.s.nombre_fiches).length;
  const issues = MUSEE.reduce((a, m) => a + m.found.length, 0);
  const plural = (k, one, many) => `${k} ${k > 1 ? many : one}`;
  $('mzTotal').innerHTML = `<b>${fiches}</b> fiches réelles · <b>${exact} / ${MUSEE.length}</b> sceaux exacts · <b>${issues}</b> ${issues > 1 ? 'anomalies' : 'anomalie'}`;
  $('mzList').innerHTML = MUSEE.map(m => {
    const open = m.s.numero === museeOpen;
    const status = m.ok ? 'Vérifié par les contrôles'
      : m.found.length ? plural(m.found.length, 'indice à examiner', 'indices à examiner') : 'Écart avec le sceau';
    return `<li class="mz-s${open ? ' on' : ''}">
      <button type="button" class="mz-row" data-n="${m.s.numero}" aria-expanded="${open}">
        <span class="mz-id">Salle ${m.s.numero}</span>
        <span class="mz-nm"><b>${m.s.nom}</b><span>${m.s.sceau} · annonce ${m.s.nombre_fiches}</span></span>
        <span class="mz-n${m.n === m.s.nombre_fiches ? '' : ' off'}">${m.n}</span>
      </button>
      <div class="mz-d"${open ? '' : ' hidden'}>
        <p class="mz-st ${m.ok ? 'ok' : 'off'}">${status} · ${m.n} fiches comptées pour ${m.s.nombre_fiches} annoncées</p>
        <ul class="mz-ck">${m.checks.map(([label, good, all]) =>
          `<li class="${good === all ? 'ok' : 'off'}"><span aria-hidden="true">${good === all ? '✓' : '!'}</span>${label}<em>${good} / ${all}</em></li>`).join('')}</ul>
        ${m.s.numero === 1 ? `<p class="meta">Dans l'enquête, cette salle est rejouée avec 3 fiches de trop et 2 fiches abîmées.</p>` : ''}
      </div>
    </li>`;
  }).join('');
  $('mzList').querySelectorAll('.mz-row').forEach(b => b.onclick = () => { const n = +b.dataset.n; museeOpen = museeOpen === n ? 0 : n; renderMusee(); $('mzList').querySelector(`[data-n="${n}"]`).focus(); });
}
function openMusee(numero){
  if (numero) museeOpen = numero;
  renderMusee(); $('musee').hidden = false; $('mzClose').focus();
}

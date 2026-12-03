/* PROOF Nocturne · Investigation state (S) and its counters. */
/* ============ state ============ */
const SCENES = ['open','case','room','recon','verdict','end'];
const CH = {open:['I','Ouverture'], case:['II',"L'affaire"], room:['III','La salle'], recon:['IV','La reconstitution'], verdict:['V','Le verdict'], end:['VI','Épilogue']};
function init(ds){
  const records = dataset(ds);
  ORIGINAL = records.filter(counts).length;
  document.querySelectorAll('.nShown').forEach(el => el.textContent = ORIGINAL);
  document.querySelectorAll('.nSeal').forEach(el => el.textContent = SEAL);
  const replay = ORIGINAL !== SEAL;
  $('gMode').textContent = replay ? 'Rejeu · données altérées' : 'Données réelles';
  $('gLine').innerHTML = replay
    ? `Dans ce rejeu, la salle en compte <span class="nShown">${ORIGINAL}</span>. Lequel croire ?`
    : `La salle en compte <span class="nShown">${ORIGINAL}</span>. Le chiffre tient-il ?`;
  $('beat1').innerHTML = replay
    ? `fiches dans la Salle 1 — Médecine et santé humaine, pour <span class="nSeal">${SEAL}</span> annoncées par le musée`
    : `fiches publiées dans la Salle 1 — Médecine et santé humaine, comme l'annonce le musée`;
  S = {ds, records, findings:detect(records), events:[], ev:0, scene:'open', reached:0, tool:'lamp', dealt:false, cmpA:null, drag:null, vi:0, closed:false, told:new Set(), reviewer:(S && S.reviewer) || '', pos:{}};
  buildCards(); buildDiag(); renderHud();
}
function compute(){
  const conf = f => f.review.status === 'confirmed';
  const ex = new Set(S.findings.filter(f => f.effect === 'exclude' && conf(f)).map(f => f.target));
  const inc = new Set(S.findings.filter(f => f.effect === 'include' && conf(f)).map(f => f.target));
  const isC = r => (counts(r) && !ex.has(r.id)) || inc.has(r.id);
  const st = S.findings.map(f => f.review.status);
  const status = st.includes('pending') ? 'needs_attention' : st.includes('needs_info') ? 'inconclusive' : 'verified_by_checks';
  return {current:S.records.filter(isC).length, isC, ex, inc, status};
}
function addEvent(type, msg){ S.ev++; S.events.push({id:'EV-'+String(S.ev).padStart(3,'0'), at:now(), type, msg}); renderLog(); }
const found = () => S.findings.filter(f => f.found);
const sgn = v => v > 0 ? '+' + v : v < 0 ? '−' + -v : '0';
const range = () => [ORIGINAL - S.findings.filter(f => f.impact < 0).length, ORIGINAL + S.findings.filter(f => f.impact > 0).length];
function setOdo(el, v){
  const s = String(v);
  if (el.children.length !== s.length) el.innerHTML = s.split('').map(() => '<span class="col">' + [...Array(10).keys()].map(x => '<span>'+x+'</span>').join('') + '</span>').join('');
  [...el.children].forEach((c,i) => c.style.transform = 'translateY(-' + s[i] + 'em)');
  el.setAttribute('aria-label', String(v));
}

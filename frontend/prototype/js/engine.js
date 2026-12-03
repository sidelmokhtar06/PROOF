/* PROOF Nocturne · The checks: the museum's own rules, same as backend/proof/subject.py. */
function dataset(ds){
  const rows = ds === 'clean' ? BASE : [...BASE, ...PLANTED];
  return rows.map(([id, titre, date, niveau, periode, sources]) =>
    ({id, f:Object.assign({titre, date, niveau, periode, sources:[...sources]}, ds === 'clean' ? {} : (DEMO_PATCH[id] || {}))}));
}
const counts = () => true;   /* the app counts every published fiche */
const VERIFIED = 'Fait historique vérifié';
const PAST = [VERIFIED, 'Technologie existante', 'Recherche en cours'], FUTURE = ['Projection scientifique', 'Scénario imaginé pour 2046'];
const SHORT = {'Fait historique vérifié':'Fait vérifié', 'Technologie existante':'Technologie', 'Recherche en cours':'Recherche', 'Projection scientifique':'Projection', 'Scénario imaginé pour 2046':'Scénario 2046'};
/* every year in a displayed date: '2005 · 2 décembre 2020' -> [2005, 2020]; 'Années 2010' -> [2010, 2019] */
const years = s => [...new Set([...(s || '').matchAll(/(?<!\d)(\d{4})(?!\d)/g)].map(m => +m[1]).concat([...(s || '').matchAll(/[Aa]nnées (\d{4})/g)].map(m => +m[1] + 9)))].sort((a, b) => a - b);
/* compact years for a card: '2017 · 2019 · 2023' -> '2017–23' */
const yLabel = d => { const y = years(d), a = y[0], b = y[y.length - 1]; return !y.length ? '—' : a === b ? String(a) : a + '–' + (Math.floor(a / 100) === Math.floor(b / 100) ? String(b).slice(2) : b); };
const allowed = periode => { const y = years(periode); return y.length && Math.max(...y) <= 2026 ? PAST : FUTURE; };
const STOP = new Set(['a','de','du','des','la','le','les','l','d','en','et','au','aux','par','pour','contre','un','une','sur','dans','avec']);
const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').split(' ').filter(w => w && !STOP.has(w)).join(' ');
/* words found in at most two real titles of a salle: sharing one makes two fiches look alike */
const rareOf = titles => { const n = {}; titles.forEach(t => new Set(norm(t).split(' ')).forEach(w => n[w] = (n[w] || 0) + 1)); return new Set(Object.keys(n).filter(w => n[w] <= 2 && w.length >= 4)); };
const RARE = rareOf(BASE.map(r => r[1]));
const shared = (a, b, rare = RARE) => { const B = new Set(norm(b.f.titre).split(' ')); return norm(a.f.titre).split(' ').filter(w => rare.has(w) && B.has(w)); };
const name = r => `${r.id} « ${r.f.titre || 'sans titre'} »`;
const TOOL = {missing_value:'lamp', duplicate:'compare', inconsistent:'chrono'};
const TOOLS = [['lamp','Lampe UV','search'],['compare','Confronter','copy'],['chrono','Chronologie','calendar']];
const TOOLNAME = {lamp:'la lampe UV', compare:'la confrontation', chrono:'la chronologie'};

/* ============ engine: the museum's own rules, same order and wording as backend/proof/subject.py ============ */
function detect(recs, rare = RARE){
  const c = recs.filter(counts), out = []; let n = 0;
  const id = () => 'F-' + String(++n).padStart(3,'0');
  const add = (f, r) => out.push(Object.assign({id:id(), target:r.id, cleared:[]}, f));
  c.filter(r => !r.f.titre || !r.f.date || !r.f.niveau).forEach(r => {
    const gone = [['titre','titre'],['date','date'],['niveau','niveau de certitude']].filter(([k]) => !r.f[k]);
    add({type:'missing_value', record_ids:[r.id], effect:'exclude', impact:-1, line:'c_missing', kind:'Donnée manquante',
      title:'Une fiche vide, publiée par erreur',
      explanation:`${name(r)} n'a ${gone.length === 1 ? 'pas de ' + gone[0][1] : 'ni ' + gone.map(g => g[1]).join(' ni ')}. Elle est pourtant comptée dans la salle.`,
      why:"Le visiteur voit une fiche de plus qu'il n'y a d'innovations présentées, et cette fiche ne dit ni quand ni à quel point c'est sûr.",
      hot:gone.map(g => g[0]),
      sugg:{confirmed:['Brouillon vide publié par erreur : fiche retirée.'],rejected:['Vraie fiche en cours de rédaction : la date et le niveau seront ajoutés.'],needs_info:["Demander à l'équipe éditoriale si cette fiche est prévue."]}}, r);
  });
  const groups = {};
  c.filter(r => r.f.titre && years(r.f.date).length).forEach(r => { const k = norm(r.f.titre) + '|' + years(r.f.date).join(','); (groups[k] = groups[k] || []).push(r); });
  Object.values(groups).filter(g => g.length > 1).forEach(g => add({type:'duplicate', record_ids:g.map(r => r.id), effect:'exclude', impact:-1, line:'c_dup', kind:'Doublon',
    title:'La même innovation, publiée deux fois',
    explanation:`${name(g[0])} et ${name(g[1])} ont le même titre à la ponctuation près et les mêmes dates (${g[0].f.date})${JSON.stringify(g[0].f.sources) === JSON.stringify(g[1].f.sources) ? ' et les mêmes sources' : ''}.`,
    why:"La salle annonce une fiche de plus qu'elle ne présente d'innovations.",
    hot:['titre','date','sources'], cleared:c.filter(r => !g.includes(r) && shared(r, g[0], rare).length),
    sugg:{confirmed:['Même innovation, mêmes dates, mêmes sources : une seule fiche saisie deux fois.'],rejected:['Deux fiches distinctes sur des étapes différentes.'],needs_info:["Demander à l'équipe éditoriale laquelle garder."]}}, g[1]));
  c.filter(r => { const y = years(r.f.date); return y.length && (Math.max(...y) > PERIOD[1] || !y.some(v => v >= PERIOD[0] && v <= PERIOD[1])); }).forEach(r => add({type:'inconsistent', record_ids:[r.id], effect:'exclude', impact:-1, line:'c_year', kind:'Incohérence',
    title:"Une fiche venue d'après le musée",
    explanation:`${name(r)} est datée de ${r.f.date}. Le musée s'arrête en ${PERIOD[1]}.`,
    why:"Soit la date est fausse, soit la fiche n'a pas sa place dans ce musée. Dans les deux cas, le nombre affiché n'est pas fiable.",
    hot:['date'],
    sugg:{confirmed:['Hors de la période du musée : fiche retirée de la salle.'],rejected:['Faute de frappe sur la date : la fiche sera corrigée.'],needs_info:["Demander la date prévue à l'équipe éditoriale."]}}, r));
  c.filter(r => r.f.niveau && r.f.periode && !allowed(r.f.periode).includes(r.f.niveau)).forEach(r => add({type:'inconsistent', record_ids:[r.id], effect:null, impact:0, line:'c_level', kind:'Incohérence',
    title:'Un futur présenté comme du présent',
    explanation:`${name(r)} est dans la partie ${r.f.periode} de la salle, mais porte le niveau « ${r.f.niveau} ». Le musée réserve cette période à « ${allowed(r.f.periode).join(' » ou « ')} ».`,
    why:"Le niveau de certitude est ce qui dit au visiteur s'il peut y croire. Le nombre de fiches ne change pas, mais cette fiche promet plus qu'elle ne prouve.",
    hot:['niveau','periode'],
    sugg:{confirmed:['Vision pour 2046 étiquetée par erreur : niveau corrigé en « Scénario imaginé pour 2046 ».'],rejected:['La fiche est mal classée dans la salle, pas mal étiquetée : elle changera de période.'],needs_info:["Demander à l'équipe éditoriale le niveau voulu."]}}, r));
  c.filter(r => r.f.niveau === VERIFIED && !r.f.sources.length).forEach(r => add({type:'missing_value', record_ids:[r.id], effect:null, impact:0, line:'c_source', kind:'Donnée manquante',
    title:'Un fait « vérifié », sans aucune source',
    explanation:`${name(r)} porte le niveau « ${VERIFIED} », mais ne cite aucune source.`,
    why:"Le musée promet qu'un fait vérifié est documenté par une source primaire ou institutionnelle. Sans source, ce badge ne peut pas être contrôlé.",
    hot:['niveau','sources'],
    sugg:{confirmed:["Sources perdues lors d'un import : à rétablir avant de garder le badge."],rejected:["Les sources sont affichées dans l'application ; seul l'export les a perdues."],needs_info:["Demander les sources à l'équipe éditoriale."]}}, r));
  out.forEach(f => { f.review = {status:'pending'}; f.tool = TOOL[f.type]; f.found = false; f.by = null; });
  return out;
}

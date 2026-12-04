/* PROOF Nocturne · Vera answers from PROOF's own data, in the page, without the AI.
   Questions about the count, the rules, a fiche's findings, the six salles or the current verdict are answered from the
   engine (the same findings the investigation uses): instant, free, and they never fail. Anything else, or a question
   asking whether a fiche is exact, goes to the online check (archiviste.js -> askVera).
   No spoilers: before the reconstruction, Vera only talks about clues the visitor has already found. */
/* ============ veralocal ============ */
const VL_N = s => ' ' + String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[’']/g, ' ').replace(/[^a-z0-9-]+/g, ' ').replace(/\s+/g, ' ') + ' ';
const VL_ONLINE = /exact|vrai|faux|correct|juste|verifi|confirm|en ligne|internet|wikipedia| web |sources? (dis|dit)|qui a |invente|decouvert par|aujourd hui/;
const VL_FICHE  = /pourquoi|probleme|suspect|signal|anomal|doublon|copie|double|compt|retir|exclu|ecart|innocent|blanchi|ressembl|regle|c est quoi|qu est ce|que dit|parle|resume|niveau|periode|badge|indice|cloche/;
const VL_COUNT  = / (17|18|19|20) |combien|d ou vient|nombre|chiffre|compte|compteur|fourchette/;
const VL_RULES  = /regle|methode|fonctionne|comment (ca|tu|vous|proof)|criteres|controles/;
const VL_FOUND  = /anomal|erreur|probleme|indice|suspect|cloche|trouve|constat/;
const VL_MUSEE  = /six salles|6 salles|autres salles|musee entier|toutes les salles| 104 |chaque salle|sceaux/;
const VL_STATUS = /verdict|statut|resultat|ou en (est|suis|sommes)|tampon|dossier/;
const VL_HELLO  = /^ (bonjour|bonsoir|salut|hello|coucou|qui es|tu es qui|vous etes qui|aide|help) /;
const VL_STATE = {needs_attention:'à examiner : des constats attendent votre verdict', inconclusive:'en suspens : des informations manquent',
                  verified_by_checks:'vérifié par les contrôles'};
const VL_REVIEW = {pending:'pas encore jugé', confirmed:'confirmé', rejected:'rejeté', needs_info:'besoin d’infos'};

const vlRevealed = () => ['recon', 'verdict', 'end'].includes(S.scene);
const vlKnown = () => S.findings.filter(f => f.found || vlRevealed());
const vlImpact = f => f.impact ? `${sgn(f.impact)} au compteur` : '0 : le nombre tient, la fiche non';
const vlRow = f => ({kind:f.kind, title:f.title, ids:f.record_ids, impact:vlImpact(f), review:f.review.status !== 'pending' ? VL_REVIEW[f.review.status] : ''});

function vlFiche(id){
  const r = S.records.find(x => x.id === id);
  const row = r ? [r.id, r.f.titre, r.f.date, r.f.niveau, r.f.periode, r.f.sources] : ficheRow(id);
  if (!row) return {text:[`Je n’ai aucune fiche ${id} dans les archives.`]};
  const [, titre, date, niveau, periode, sources] = row;
  const text = [`${id} « ${titre || 'sans titre'} » · ${date || 'sans date'} · ${niveau || 'sans niveau de certitude'}${periode ? ' · partie ' + periode : ''} · ${sources.length} source${sources.length > 1 ? 's' : ''}.`];
  if (!r){
    const salle = SALLES.find(s => id.startsWith(s.prefixe + '-'));
    text.push(`Elle est dans la Salle ${salle.numero} — ${salle.nom}. Sur les vraies fiches de cette salle, les cinq règles ne trouvent rien.`);
    return {text, ids:[], online:id};
  }
  const mine = vlKnown().filter(f => f.record_ids.includes(id));
  const lookalike = vlKnown().find(f => f.cleared.some(c => c.id === id));
  const alike = lookalike && `Elle ressemble à ${lookalike.record_ids.join(' et ')} (un mot rare en commun), mais ses dates diffèrent. Similaire n’est pas doublon : la règle des doublons ne la retire pas.`;
  if (mine.length){
    mine.forEach(f => text.push(`${f.explanation} ${f.why}`));
    if (alike) text.push(alike);
    return {text, rows:mine.map(vlRow), ids:[id], online:niveau && !FUTURE.includes(niveau) ? id : null};
  }
  if (alike) text.push(alike);
  else if (!vlRevealed() && S.findings.length) text.push('Aucune règle ne l’a encore signalée dans votre enquête. Passez-la sous la lampe, confrontez-la, placez-la sur la chronologie.');
  else text.push('Aucune des cinq règles ne la signale : elle compte une fois, comme il se doit.');
  return {text, ids:[id], online:niveau && !FUTURE.includes(niveau) ? id : null};
}

function vlCount(){
  const known = vlKnown(), F = S.findings, text = [];
  if (!F.length) return {text:[`La salle compte ${ORIGINAL} fiches, exactement ce qu’annonce le sceau du musée (${SEAL}). Les cinq règles ne trouvent rien sur ces vraies fiches : PROOF n’invente pas de problème.`]};
  text.push(`Le musée publie ${SEAL} fiches. Dans ce rejeu, la salle en compte ${ORIGINAL} : la règle compte chaque fiche publiée une fois, et chacune doit dire quand, à quel point c’est sûr, et d’où ça vient.`);
  if (!known.length) text.push('Vous n’avez encore relevé aucun indice. Les fiches sont sur la table : à vous de chercher ce qui gonfle le chiffre.');
  else if (!vlRevealed()) text.push(`Vous avez relevé ${known.length} indice${known.length > 1 ? 's' : ''} pour l’instant. La table n’a peut-être pas dit son dernier mot.`);
  else {
    const [lo, hi] = range(), c = compute();
    text.push(`Selon vos verdicts, le vrai chiffre est entre ${lo} et ${hi}. Il vaut ${c.current} pour l’instant ; le dossier est ${VL_STATE[c.status]}.`);
  }
  return {text, rows:known.map(vlRow), ids:[...new Set(known.flatMap(f => f.record_ids))]};
}

function vlRules(){
  return {text:['PROOF applique les règles que le musée écrit lui-même dans son « Mode de lecture ». Trois retirent une fiche du compte, deux ne changent pas le nombre mais signalent une fiche qui promet plus qu’elle ne prouve. L’original est toujours gardé, et c’est vous qui tranchez.'],
    rows:[
      {kind:'Fiche complète', title:'Un titre, une date et un niveau de certitude', impact:'−1 si absent'},
      {kind:'Fiche unique', title:'Même titre (accents et petits mots ignorés) et mêmes années : une seule fiche', impact:'−1 par copie'},
      {kind:'Période', title:'Au moins une date entre 2006 et 2046, aucune après 2046', impact:'−1 si hors période'},
      {kind:'Niveau et période', title:'2006–2026 : fait, technologie ou recherche · 2026–2046 : projection ou scénario', impact:'0, signalé'},
      {kind:'Source d’un fait', title:'Un « Fait historique vérifié » cite au moins une source', impact:'0, signalé'},
    ]};
}

function vlMusee(){
  const fiches = MUSEE.reduce((a, m) => a + m.n, 0), exact = MUSEE.filter(m => m.n === m.s.nombre_fiches).length;
  const issues = MUSEE.reduce((a, m) => a + m.found.length, 0);
  return {text:[`Sur les vraies fiches des six salles (${fiches} en tout), les cinq règles trouvent ${issues} anomalie${issues > 1 ? 's' : ''}, et ${exact} sceau${exact > 1 ? 'x' : ''} sur ${MUSEE.length} annoncent exactement le bon nombre. Le menu Outils → « Les six salles » montre le détail.`],
    rows:MUSEE.map(m => ({kind:`Salle ${m.s.numero}`, title:m.s.nom, impact:`${m.n} / ${m.s.nombre_fiches} · ${m.ok ? 'exact' : 'à revoir'}`}))};
}

function vlStatus(){
  const c = compute(), F = S.findings, done = F.filter(f => f.review.status !== 'pending').length;
  if (!F.length) return {text:[`La salle affiche ${ORIGINAL} fiches et aucune règle ne signale d’écart : le dossier est ${VL_STATE.verified_by_checks}.`]};
  if (!vlRevealed()) return {text:[`Le verdict vient après l’enquête. Pour l’instant, vous avez relevé ${vlKnown().length} indice${vlKnown().length > 1 ? 's' : ''} sur la table.`]};
  return {text:[`Valeur affichée : ${ORIGINAL}. Après vos verdicts : ${c.current}. ${done} constat${done > 1 ? 's' : ''} jugé${done > 1 ? 's' : ''} sur ${F.length} ; le dossier est ${VL_STATE[c.status]}.`],
    rows:F.map(vlRow)};
}

/* -> {text:[...], rows?:[{kind,title,ids?,impact,review?}], ids?:[...], online?:ficheId} or null (ask online) */
function veraLocal(question, ficheId, named){
  const q = VL_N(question);
  /* a fiche only carried over by the context chip doesn't take over a general question ("pourquoi 20 ?") */
  if (!named && (VL_COUNT.test(q) || VL_MUSEE.test(q) || VL_STATUS.test(q))) ficheId = null;
  if (VL_HELLO.test(q)) return {text:['Je suis Vera, l’archiviste du musée. Je connais chaque fiche de la salle et les règles qui les comptent ; pour une date ou une découverte, je vais vérifier en ligne et je cite mes sources. Le tampon, c’est vous.']};
  if (VL_RULES.test(q) && !/[a-z]-\d{2}/.test(q)) return vlRules();
  if (VL_ONLINE.test(q)) return null;
  /* "M-03", "Et M-03 ?", "la fiche M-19" : a bare mention of a fiche */
  const bare = named && q.replace(/[a-z]-\d{2}/g, ' ').split(' ').filter(w => w && !/^(et|la|le|de|du|sur|fiche|fiches|alors|puis|aussi|quoi|ou)$/.test(w)).length === 0;
  if (ficheId && (VL_FICHE.test(q) || bare)) return vlFiche(ficheId);
  if (VL_MUSEE.test(q)) return vlMusee();
  if (VL_STATUS.test(q)) return vlStatus();
  if (VL_COUNT.test(q) || (!ficheId && VL_FOUND.test(q))) return vlCount();
  return null;
}

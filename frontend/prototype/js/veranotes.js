/* PROOF Nocturne · Vera's notes on the table (chapter III). Rest the pointer on a fiche, or focus it: the words Vera
   searched rise from the card like dust in the lamp light, then settle into a paper slip with her seal. Move to another
   fiche and the slip dissolves while the next one forms.
   Hovering never spends the AI budget: it shows what Vera already knows (GET /api/vera/checks/: checks saved ahead of
   time, or asked live by anyone in the last 6 hours), and projections are "non vérifiable" without asking.
   A live search for an unchecked fiche needs a click ("Enquêter en ligne") or the V key. It costs several model calls. */
/* ============ veranotes ============ */
const VN_FUTURE = ['Projection scientifique', 'Scénario imaginé pour 2046'];
const VN_DWELL = 420, VN_DWELL_WARM = 140, VN_GRACE = 220;
const vnQuestion = id => `La fiche ${id} est-elle exacte ?`;   /* the saved question: answered from cache, shared with everyone */
const vnMemo = {};          /* id -> VeraAnswer, known this visit */
const vnSeen = new Set();   /* fiches whose notes were already shown once: later visits are compact */
let vnChecks = null;        /* Promise<boolean>: saved checks loaded */
let vnLive = null;          /* {id, words:[], ctl} the one live search in progress */
let vnCur = null, vnTimer = 0, vnLeave = 0, vnWarmUntil = 0;

/* GET /vera/checks/ for some fiches: a read, never an AI call. Resolves true when the server answered. */
const vnAsked = {};         /* id -> when the server was last asked about it */
async function vnFetch(ids){
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 5000);
  try {
    const res = await fetch(`${API_BASE}/vera/checks/?ids=${encodeURIComponent(ids.join(','))}&scenario=${proofScenario()}`, {signal:ctl.signal, headers:{'X-Proof-Visitor':VISIT_ID}});
    if (!res.ok){
      console.warn(res.status === 404
        ? `PROOF: ${API_BASE}/vera/checks/ is missing. The backend predates Vera's notes: restart it.`
        : `PROOF: Vera's notes could not load (HTTP ${res.status}).`);
      return false;
    }
    const {checks} = await res.json();
    const at = performance.now(); ids.forEach(id => { vnAsked[id] = at; });
    Object.entries(checks || {}).forEach(([id, a]) => { vnMemo[id] ??= a; });
    return true;
  } catch { return false; } finally { clearTimeout(t); }
}
/* the first hover reads Vera's notes on every fiche at once, so the next cards open without waiting */
function vnLoad(){
  vnChecks ??= vnFetch([...new Set([...S.records.map(r => r.id), ...ALL_FICHES.map(r => r[0])])]);
  /* a failure is not remembered: the next hover tries again (server restarted, wifi back) */
  vnChecks.then(ok => { if (!ok) vnChecks = null; });
  return vnChecks;
}
/* that snapshot ages: a fiche with no notes in it may have been checked since (precheck, another visitor).
   Hovering it asks again for that fiche alone, at most every 8 s. */
function vnRefresh(id){
  return performance.now() - (vnAsked[id] || -Infinity) < 8000 ? Promise.resolve(true) : vnFetch([id]);
}
/* Vera's notes belong to one dataset: switching between the replay and the real fiches starts a fresh notebook
   (M-14 is "Technologie existante" in one, a 2046 scenario in the other) */
let vnDs = null;
function vnSync(){
  if (vnDs === S.ds) return;
  vnDs = S.ds; vnLive?.ctl.abort(); vnClose(true);
  Object.keys(vnMemo).forEach(k => delete vnMemo[k]); Object.keys(vnAsked).forEach(k => delete vnAsked[k]);
  vnSeen.clear(); vnChecks = null;
}
/* called by the chat when it answers the saved question about a fiche */
function noteAnswer(a){ vnSync(); if (a && a.fiche_id && a.question && vnNorm(a.question) === vnNorm(vnQuestion(a.fiche_id))) { vnMemo[a.fiche_id] = a; vnPin(a.fiche_id); } }
const vnNorm = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();

/* The verdicts the code gives without the AI, on the fiche as the table shows it. Same rules and words as the
   backend (vera.code_verdict): no date = nothing to confront; no source can confirm the future, whatever level
   the fiche claims. That last one backs the clue on M-14 without revealing its real level. */
const vnYears = s => [...new Set([...(s || '').matchAll(/(?<!\d)(\d{4})(?!\d)/g)].map(m => +m[1]))].sort((a, b) => a - b);
function vnCodeVerdict(id, f){
  const ys = vnYears(f.date);
  if (!ys.length) return `Rien à vérifier : ${id} n’a pas de date. Une affirmation sans date ne peut pas être confrontée aux sources.`;
  if (VN_FUTURE.includes(f.niveau)) return `Non vérifiable : ${id} est une projection (${f.niveau}). Aucune source ne peut encore confirmer l’avenir ; je peux vérifier où en est la recherche aujourd’hui.`;
  if (ys[0] > new Date().getFullYear()) return `Non vérifiable : ${id} se présente comme « ${f.niveau || 'sans niveau'} », mais ses dates (${f.date}) sont dans l’avenir. Aucune source ne peut confirmer aujourd’hui ce qui n’existe pas encore.`;
  return null;
}
/* what Vera can say about a fiche right now, without spending anything */
function vnKnown(id){
  /* the code's verdict first: it wins over any AI answer saved for the same fiche (M-19, an empty draft) */
  const r = rec(id), said = r && vnCodeVerdict(id, r.f);
  if (said) return {kind:'answer', a:vnMemo[id] = {status:'not_checkable', fiche_id:id, steps:[], evidence:[], dates:[], answer:said}};
  if (vnMemo[id]) return {kind:'answer', a:vnMemo[id]};
  if (vnLive && vnLive.id === id) return {kind:'live'};
  return {kind:'unknown'};
}

/* the words that rise: what she typed into her searches, then where she read */
const VN_STOP = new Set('les des une pour avec dans sur par est sont the and for with from official approval site'.split(' '));
function vnWords(a, id){
  const w = [];
  (a.steps || []).forEach(s => String(s.input).split(/\s+/).forEach(x => { x = x.replace(/[«»"(),.:;]/g, ''); if (x.length > 3 && !VN_STOP.has(x.toLowerCase())) w.push(x); }));
  (a.evidence || []).forEach(e => e.domain && w.push(e.domain));
  if (!w.length){ const r = rec(id); String(r ? r.f.titre : '').split(/\s+/).forEach(x => x.length > 4 && w.push(x)); if (r?.f.niveau) w.push(r.f.niveau); }
  return [...new Set(w)].slice(0, 12);
}

/* ---- the halo: a cloud of words + a paper slip, fixed next to the card ---- */
function vnPlace(h, el){
  const r = el.getBoundingClientRect(), W = 268, gap = 14, top0 = 72;
  const slipH = h.querySelector('.vn-slip').offsetHeight || 150;
  let side = 'r', left = r.right + gap;
  if (left + W > innerWidth - 12){ side = 'l'; left = r.left - gap - W; }
  if (left < 12){ side = 'b'; left = Math.min(Math.max(12, r.left), innerWidth - W - 12); }
  let top = side === 'b' ? r.bottom + gap : r.top - 4;
  top = Math.max(top0, Math.min(top, innerHeight - slipH - 16));
  h.style.left = left + 'px'; h.style.top = top + 'px'; h.dataset.side = side;
}
function vnOpen(id){
  const el = card(id); if (!el) return;
  if (vnCur && vnCur.id === id) return;
  vnClose(true);
  const h = document.createElement('div');
  h.className = 'vn'; h.dataset.id = id;
  h.innerHTML = `<div class="vn-cloud" aria-hidden="true"><i class="vn-mist"></i><i class="vn-mist b"></i></div>
    <div class="vn-slip" role="status" aria-live="polite"><div class="vn-h"><span class="c-id">${esc(id)}</span><span>Notes de Vera</span></div><div class="vn-body"></div></div>`;
  document.body.append(h);
  vnCur = {id, h, el, t:0};
  h.addEventListener('pointerenter', () => clearTimeout(vnLeave));
  h.addEventListener('pointerleave', () => vnScheduleClose());
  h.addEventListener('click', vnClick);
  vnRender();
  vnPlace(h, el);
  requestAnimationFrame(() => h.classList.add('on'));
}
function vnClose(quick){
  clearTimeout(vnLeave);
  if (!vnCur) return;
  const {h} = vnCur; vnCur = null; vnWarmUntil = performance.now() + 900;
  h.classList.remove('on'); h.classList.add('off');
  setTimeout(() => h.remove(), reduce ? 0 : quick ? 380 : 520);
}
function vnScheduleClose(){ clearTimeout(vnLeave); vnLeave = setTimeout(() => vnClose(), VN_GRACE); }

const vnBody = html => { if (vnCur) { vnCur.h.querySelector('.vn-body').innerHTML = html; vnPlace(vnCur.h, vnCur.el); } };
function vnWord(text, i){
  if (!vnCur || reduce) return;
  const c = vnCur.h.querySelector('.vn-cloud'), s = document.createElement('span');
  s.className = 'vn-w'; s.textContent = text;
  const ang = 200 + (i * 47) % 140, rad = 40 + (i % 3) * 26;   /* a fan above the edge facing the card */
  s.style.cssText = `--x:${Math.round(Math.cos(ang * Math.PI / 180) * rad * 1.5)}px;--y:${Math.round(Math.sin(ang * Math.PI / 180) * rad * .8)}px;--r:${(i % 5) - 2}deg`;
  c.append(s);
  setTimeout(() => s.remove(), 2600);
}

/* decides what the slip shows; replays the search the first time, compact afterwards */
async function vnRender(){
  if (!vnCur) return;
  const cur = vnCur, id = cur.id, t = ++cur.t, alive = () => vnCur === cur && cur.t === t;
  let k = vnKnown(id);
  if (k.kind === 'unknown' && !vnMemo[id]){
    vnBody(`<p class="vn-wait">J’ouvre mes notes…</p>`); cur.h.classList.add('searching');
    let ok = await vnLoad(); if (!alive()) return;
    if (ok && !vnMemo[id]){ ok = await vnRefresh(id); if (!alive()) return; }
    cur.h.classList.remove('searching');
    k = vnKnown(id);
    if (k.kind === 'unknown') return vnBody(ok ? vnUnknownHtml(id) : `<p class="vn-a">Les archives externes sont fermées cette nuit : je ne peux pas consulter mes notes.</p>`);
  }
  if (k.kind === 'live') return vnShowLive();
  const a = k.a, first = !vnSeen.has(id);
  if (first && !reduce){
    cur.h.classList.add('searching');
    const words = vnWords(a, id), n = a.steps?.length || 0;
    vnBody(`<p class="vn-wait">${n ? `Je relis mes ${n} recherche${n > 1 ? 's' : ''}…` : 'Je relis la fiche…'}</p>`);
    /* short on purpose: the words are decoration, the verdict is what the visitor came for (~0.8 s).
       The last words keep rising behind the slip after it has settled. */
    words.slice(0, 8).forEach((w, i) => setTimeout(() => alive() && vnWord(w, i), i * 70));
    await new Promise(r => setTimeout(r, 780)); if (!alive()) return;
    cur.h.classList.remove('searching');
  }
  vnResult(a, first);
}
function vnResult(a, first){
  if (!vnCur) return;
  const id = vnCur.id; vnSeen.add(id); vnPin(id);
  const n = a.evidence?.length || 0, doms = [...new Set((a.evidence || []).map(e => e.domain).filter(Boolean))].slice(0, 2);
  const date = a.checked_at ? new Date(a.checked_at).toLocaleDateString('fr-FR', {day:'numeric', month:'long'}) : '';
  const f = rec(id)?.f || {};
  const more = a.status !== 'not_checkable'
    ? `<button type="button" class="vn-btn" data-act="proofs">Voir ses preuves<kbd>V</kbd></button>`
    : VN_FUTURE.includes(f.niveau) ? `<button type="button" class="vn-btn" data-act="today">Où en est la recherche ?<kbd>V</kbd></button>` : '';
  /* a "verified fact" that cites nothing (M-03 in the replay): the sources are hers, the fiche still owes them */
  const owes = n && f.niveau === VERIFIED && !(f.sources || []).length
    ? `<p class="vn-note">La fiche ne cite aucune source : celles-ci viennent de mes recherches. Elle doit les citer.</p>` : '';
  vnBody(`<div class="vn-seal">${seal(a.status, false, a.strength)}</div>
    <p class="vn-a">${esc(a.answer || '')}</p>${owes}
    ${n ? `<p class="vn-m">${n} source${n > 1 ? 's' : ''}${doms.length ? ' · ' + doms.map(esc).join(', ') : ''}${date ? ' · vérifié le ' + date : ''}</p>` : ''}
    ${more}
    <p class="vn-foot">Je vérifie ce que dit la fiche, pas si elle doit être comptée.</p>`);
  vnCur.h.classList.toggle('settle', first && !reduce);
}
function vnUnknownHtml(id){
  const busy = vnLive && vnLive.id !== id;
  return `<p class="vn-a">Je n’ai pas encore enquêté sur cette fiche.</p>
    <p class="vn-m">${busy ? `J’enquête déjà sur ${esc(vnLive.id)}. Une fiche à la fois.` : 'Quelques recherches en ligne, 20 à 30 secondes. Vous pourrez continuer pendant ce temps.'}</p>
    <button type="button" class="vn-btn" data-act="live"${busy ? ' disabled' : ''}>Enquêter en ligne<kbd>V</kbd></button>`;
}
/* a live search takes 20-30 s: show that it moves (search count, seconds, the current query) and that the
   visitor doesn't have to wait for it */
const vnElapsed = () => vnLive ? Math.round((performance.now() - vnLive.t0) / 1000) + ' s' : '';
const vnProgress = () => `${vnLive.words.length ? 'Recherche ' + vnLive.words.length : 'Je lis la fiche'} · <span class="vn-t">${vnElapsed()}</span>`;
setInterval(() => { const el = vnCur && vnLive && vnCur.id === vnLive.id && vnCur.h.querySelector('.vn-t'); if (el) el.textContent = vnElapsed(); }, 1000);
function vnShowLive(){
  if (!vnCur || !vnLive || vnLive.id !== vnCur.id) return;
  vnCur.h.classList.add('searching');
  const last = vnLive.words[vnLive.words.length - 1];
  vnBody(`<p class="vn-wait">${vnProgress()}</p>
    <p class="vn-m vn-q">${last ? `« ${esc(last)} »` : 'Je prépare mes recherches…'}</p>
    <p class="vn-a">Continuez l’enquête : je pose mon sceau sur la fiche quand j’ai fini.</p>
    <button type="button" class="vn-btn ghost" data-act="stop">Arrêter</button>`);
  vnLive.words.slice(-6).forEach((w, i) => vnWord(w.split(/\s+/).slice(0, 3).join(' '), i));
}

/* ---- the live search, only on request ---- */
async function vnInvestigate(id){
  if (vnLive) return;
  const ctl = new AbortController();
  vnLive = {id, words:[], ctl, t0:performance.now()};
  card(id)?.classList.add('vn-busy');   /* a ring turns on the card while she searches, even after the pointer leaves */
  vnShowLive();
  try {
    const a = await askVera(vnQuestion(id), {ficheId:id, signal:ctl.signal, onEvent: e => {
      if (e.type !== 'search') return;
      vnLive.words.push(String(e.input));
      if (vnCur && vnCur.id === id){
        String(e.input).split(/\s+/).filter(x => x.length > 3 && !VN_STOP.has(x.toLowerCase())).slice(0, 4).forEach((w, i) => vnWord(w, vnLive.words.length * 4 + i));
        const m = vnCur.h.querySelector('.vn-q'), w = vnCur.h.querySelector('.vn-wait');
        if (m) m.textContent = `« ${e.input} »`;
        if (w) w.innerHTML = vnProgress();
      }
    }});
    vnMemo[id] = a; vnLive = null; card(id)?.classList.remove('vn-busy');
    if (sfx[(SEALS[a.status] || {}).say]) sfx[SEALS[a.status].say]();
    if (vnCur && vnCur.id === id){ vnCur.h.classList.remove('searching'); vnResult(a, true); }
    else {   /* the visitor moved on: tell them in Vera's subtitles, and leave the seal on the card */
      vnSeen.add(id); vnPin(id); ping([id]);
      if (S.scene === 'room') sayFree(`${id} · ${(SEALS[a.status] || SEALS.not_found).w}. Survolez la fiche pour lire mes notes.`, false);
    }
  } catch (e){
    vnLive = null; card(id)?.classList.remove('vn-busy');
    if (vnCur && vnCur.id === id){
      vnCur.h.classList.remove('searching');
      vnBody(`<p class="vn-a">${esc(e.code === 'cancelled' ? 'Recherche arrêtée.' : ASK_ERR[e.code] || e.message || 'Erreur.')}</p>`);
    }
  }
}
function vnAct(act, id){
  if (act === 'live') vnInvestigate(id);
  else if (act === 'stop') vnLive?.ctl.abort();
  else if (act === 'proofs'){ vnClose(); openAsk(); submitAsk(vnQuestion(id)); }
  else if (act === 'today'){ vnClose(); openAsk(); submitAsk(`Où en est la recherche aujourd’hui sur la fiche ${id} ?`); }
}
function vnClick(e){ const b = e.target.closest('.vn-btn'); if (b && !b.disabled && vnCur) vnAct(b.dataset.act, vnCur.id); }

/* a small seal glyph stays on the card once Vera's notes have been seen */
function vnPin(id){
  const el = card(id), a = vnMemo[id]; if (!el || !a) return;
  let p = el.querySelector('.c-vera');
  if (!p){ p = document.createElement('i'); p.className = 'c-vera'; p.setAttribute('aria-hidden', 'true'); el.querySelector('.c-id').append(p); }
  const k = SEALS[a.status] || SEALS.not_found;
  p.className = 'c-vera s-' + k.c; p.textContent = k.g; p.title = 'Vera : ' + k.w;
}

/* ---- when to show it ---- */
function vnAllowed(){
  return S.scene === 'room' && !S.drag && !(S.tool === 'compare' && S.cmpA)
    && $('confront').hidden && $('clue').hidden && $('drawer').hidden && $('musee').hidden && $('inter').hidden;
}
function vnHover(id){
  vnSync();
  clearTimeout(vnTimer); clearTimeout(vnLeave);
  if (vnCur && vnCur.id === id) return;
  if (vnCur) vnClose(true);
  const warm = performance.now() < vnWarmUntil;
  vnTimer = setTimeout(() => { if (vnAllowed()) vnOpen(id); }, warm ? VN_DWELL_WARM : VN_DWELL);
}
const vnCards = $('cards');
vnCards.addEventListener('pointerover', e => {
  if (e.pointerType === 'touch') return;
  const el = e.target.closest('.card'); if (el) vnHover(el.dataset.id);
});
vnCards.addEventListener('pointerout', e => {
  const el = e.target.closest('.card'); if (!el || el.contains(e.relatedTarget)) return;
  clearTimeout(vnTimer);
  if (e.relatedTarget?.closest?.('.vn')) return;
  if (!e.relatedTarget?.closest?.('.card')) vnScheduleClose();
});
vnCards.addEventListener('focusin', e => { const el = e.target.closest('.card'); if (el && el.matches(':focus-visible')) vnHover(el.dataset.id); });
vnCards.addEventListener('focusout', e => { if (!e.relatedTarget?.closest?.('.vn')) { clearTimeout(vnTimer); vnScheduleClose(); } });
/* picking a card up, using a tool, scrolling or leaving the room: the notes go away */
tbEl.addEventListener('pointerdown', () => { clearTimeout(vnTimer); vnClose(true); });
addEventListener('scroll', () => vnCur && vnClose(true), true);
addEventListener('resize', () => vnCur && vnClose(true));
setInterval(() => { if (vnCur && !vnAllowed()) vnClose(true); }, 400);
/* V on a focused or hovered card: investigate, or open her proofs in the chat. Escape closes the notes first. */
addEventListener('keydown', e => {
  if (!vnCur) return;
  if (e.key === 'Escape'){ e.stopImmediatePropagation(); clearTimeout(vnTimer); vnClose(); return; }
  if ((e.key === 'v' || e.key === 'V') && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) && !e.metaKey && !e.ctrlKey && !e.altKey){
    const b = vnCur.h.querySelector('.vn-btn:not([disabled])'); if (b){ e.preventDefault(); vnAct(b.dataset.act, vnCur.id); }
  }
}, true);

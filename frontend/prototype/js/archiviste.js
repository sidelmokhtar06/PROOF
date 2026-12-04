/* PROOF Nocturne · Talk to Vera: a launcher bottom-right opens a conversation with the archivist.
   Each question goes to the API (docs/HANDOFF.md §7); the answer keeps one seal language
   (shape + word + colour, never colour alone) and the code's verdict over the AI's.
   A fiche named in a question (M-07) stays in context for the follow-ups, shown as a chip the visitor can remove. */
/* ============ archiviste ============ */
const SEALS = {
  corroborated: {w:'Corroboré',      g:'✓', c:'ok',    say:'chime'},
  to_qualify:   {w:'À nuancer',      g:'◐', c:'warm',  say:'tick'},
  contradicted: {w:'Contredit',      g:'✕', c:'fluo',  say:'buzz'},
  not_found:    {w:'Introuvable',    g:'○', c:'dim',   say:'thud'},
  not_checkable:{w:'Non vérifiable', g:'▨', c:'hatch', say:'tick'},
  unsupported:  {w:'Non étayé',      g:'?', c:'dim',   say:'buzz'},
};
const TOOL_NAME = {chercher_wikipedia:'Wikipédia', chercher_web:'Web', lire_page:'Lecture'};
const QUALITY = {reference:'Source de référence', press:'Presse', other:'Autre source'};
/* The fiche questions are checked ahead of time (manage.py vera_precheck): instant, no AI call. */
const ASK_SUGG = [
  'D’où vient ce chiffre ?',          /* answered in the page from PROOF's own data (veralocal.js) */
  'La fiche M-07 est-elle exacte ?',
  'La fiche M-03 est-elle exacte ?',
  'La fiche M-14 peut-elle être vérifiée aujourd’hui ?',
];
const ASK_ERR = {
  offline:'Les archives externes sont fermées cette nuit : le serveur PROOF ne répond pas.',
  vera_unavailable:'Les archives externes sont fermées cette nuit. Réessayez dans un moment.',
  timeout:'Je cherche depuis trop longtemps. Posez-moi une question plus précise.',
  rate_limited:'J’ai beaucoup cherché ce soir. Réessayez dans un moment.',
  not_found:'Cette fiche n’existe pas dans les archives.',
};
const ALL_FICHES = [...BASE, ...PLANTED, ...OTHER];
const ficheRow = id => ALL_FICHES.find(r => r[0] === id);
const seal = (s, big, strength) => { const k = SEALS[s] || SEALS.not_found;
  const weak = strength === 'weak' ? '<small> · source faible</small>' : '';
  return `<span class="seal s-${k.c}${big ? ' big' : ''}${weak ? ' weak' : ''}"><i aria-hidden="true">${k.g}</i>${k.w}${weak}</span>`; };

const ask = $('ask'), askQ = $('askQ'), thread = $('askThread'), fab = $('veraFab'), askCtx = $('askCtx'), askState = $('askState');
let askCtl = null, askOpener = null, ctxFiche = null, asked = 0;

/* ---- open / close ---- */
function openAsk(question){
  if (ask.hidden){
    askOpener = document.activeElement; ask.hidden = false;
    fab.setAttribute('aria-expanded', 'true'); document.body.classList.add('ask-open');
    if (!thread.children.length) greet();
  }
  apiWarm();
  if (question) askQ.value = question;
  grow(); askQ.focus();
}
function closeAsk(){
  ask.hidden = true; fab.setAttribute('aria-expanded', 'false'); document.body.classList.remove('ask-open');
  (askOpener && askOpener !== document.body ? askOpener : fab).focus?.(); askOpener = null;
}

/* ---- the thread ---- */
function bubble(who, html){
  const li = document.createElement('li'); li.className = 'msg ' + who; li.innerHTML = html;
  thread.append(li); thread.scrollTop = thread.scrollHeight; return li;
}
function greet(){
  bubble('vera', `<p class="ask-a">Bonsoir. Je suis Vera, l’archiviste du musée. Demandez-moi ce que vous voulez sur les fiches : une date, une découverte, une source. Je cherche, je cite, vous décidez.</p>
    <div class="ask-sugg">${ASK_SUGG.map(q => `<button type="button" class="chip">${esc(q)}</button>`).join('')}</div>`);
}
function resetAsk(){
  askCtl?.abort(); askCtl = null; thread.innerHTML = ''; asked = 0; setCtx(null); setBusy(false);
  $('askReset').hidden = true; greet(); askQ.focus();
}

/* ---- the fiche in context ---- */
function setCtx(id){
  ctxFiche = id && ficheRow(id) ? id : null;
  askCtx.hidden = !ctxFiche;
  askCtx.innerHTML = ctxFiche ? `<span class="meta">À propos de</span><b>${esc(ctxFiche)}</b><span class="t">${esc(ficheRow(ctxFiche)[1])}</span>
    <button type="button" class="ask-icon sm" id="askCtxX" aria-label="Ne plus parler de ${esc(ctxFiche)}" title="Retirer"><svg class="ic" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg></button>` : '';
}
askCtx.addEventListener('click', e => { if (e.target.closest('#askCtxX')){ setCtx(null); askQ.focus(); } });

/* ---- composer ---- */
function grow(){ askQ.style.height = 'auto'; askQ.style.height = Math.min(askQ.scrollHeight, 132) + 'px'; }
function setBusy(on){
  ask.classList.toggle('busy', on); fab.classList.toggle('talking', on); ask.querySelector('.ask-head').classList.toggle('talking', on);
  askState.textContent = on ? 'Vera cherche dans les archives…' : 'Archiviste du musée · cherche en ligne';
  const b = $('askSend'); b.classList.toggle('stop', on); b.setAttribute('aria-label', on ? 'Arrêter la recherche' : 'Envoyer');
  b.innerHTML = on
    ? '<svg class="ic" width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/></svg>'
    : '<svg class="ic" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>';
}

const isFollowUp = q => {
  /* "a-t-elle", "est-il": question inversion, not a pronoun pointing back at the fiche */
  const n = ' ' + q.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/-(t-)?(elles?|ils?)\b/g, ' ').replace(/[^a-z0-9]+/g, ' ') + ' ';
  return n.trim().split(' ').length <= 4
    || /^ (et|mais|alors|donc|pourquoi|comment) /.test(n)
    || / (elle|il|ca|cela|celle|celle ci|cette fiche|la fiche|sa|son|ses|leur|leurs) /.test(n);
};

async function submitAsk(question){
  question = question.trim(); if (!question || askCtl) return;
  const named = (question.toUpperCase().match(/\b([A-Z]-\d{2})\b/) || [])[1] || null;
  if (named) setCtx(named);
  /* The chip carries over only to a real follow-up ("et sa date ?", "elle vient d'où ?", a few words). A question with
     its own subject ("Qui a découvert les cellules iPS ?") clears it: sent with the fiche, the code would judge the
     answer against that fiche's dates. */
  else if (ctxFiche && !isFollowUp(question)) setCtx(null);
  const ficheId = named || ctxFiche;
  askQ.value = ''; grow();
  bubble('me', `<p>${esc(question)}</p>${ficheId && !named ? `<span class="meta">à propos de ${esc(ficheId)}</span>` : ''}`);
  asked++; $('askReset').hidden = false;
  /* questions about PROOF's own data are answered in the page (veralocal.js): instant, no AI call */
  const loc = typeof veraLocal === 'function' ? veraLocal(question, ficheId, !!named) : null;
  if (loc){ renderLocal(bubble('vera', ''), loc); return; }
  const msg = bubble('vera pending', `<ol class="ask-log"><li>Je lis votre question…</li></ol>`), log = msg.querySelector('.ask-log');
  const line = (html, key) => { const li = document.createElement('li'); li.innerHTML = html; if (key) li.dataset.k = key; log.append(li); thread.scrollTop = thread.scrollHeight; return li; };
  const ctl = askCtl = new AbortController(); setBusy(true);
  const t0 = performance.now();
  try {
    const a = await askVera(question, {ficheId, signal:ctl.signal, onEvent: e => {
      if (e.type === 'thinking'){ if (e.turn > 1) line('Je compare ce que j’ai trouvé…'); }
      else if (e.type === 'provider_fallback') line('Gemini est indisponible. J’essaie OpenRouter.');
      else if (e.type === 'search') line(`<b>${TOOL_NAME[e.tool] || e.tool}</b> · « ${esc(e.input)} » <span class="st">…</span>`, e.tool + '|' + e.input);
      else if (e.type === 'step'){
        const li = [...log.children].find(x => x.dataset.k === e.tool + '|' + e.input && !x.dataset.done);
        if (li){ li.dataset.done = 1; li.querySelector('.st').textContent = e.results ? `${e.results} résultat${e.results > 1 ? 's' : ''} · ${(e.ms / 1000).toFixed(1)} s` : 'rien'; }
      }
    }});
    renderAnswer(msg, a, performance.now() - t0);
  } catch (e){
    msg.classList.remove('pending');
    msg.innerHTML = e.code === 'cancelled'
      ? '<p class="ask-err">Recherche arrêtée.</p>'
      : `<p class="ask-err">${esc(ASK_ERR[e.code] || e.message || 'Erreur.')}</p>`;
  } finally {
    if (ctl === askCtl){ askCtl = null; setBusy(false); }
    thread.scrollTop = thread.scrollHeight;
  }
}

function renderAnswer(msg, a, ms){
  const k = SEALS[a.status] || SEALS.not_found;
  if (sfx[k.say]) sfx[k.say]();
  const overruled = a.model_status && a.model_status !== a.status
    ? `<p class="ask-over">Je proposais ${seal(a.model_status)} Les preuves vérifiées ne suivent pas : ${seal(a.status)}</p>` : '';
  const dates = a.dates.length ? `<ul class="ask-dates">${a.dates.map(d =>
    `<li><span class="y">${d.year}</span>${seal(d.status, false, d.strength)}${d.source_year && d.source_year !== d.year ? `<span class="meta">sources : ${d.source_year}</span>` : ''}</li>`).join('')}</ul>` : '';
  const ev = a.evidence.map(e => `<li class="slip${e.quote_found && e.on_topic !== false ? '' : ' bad'}">
      <div class="meta"><b>${esc(e.domain || 'source inconnue')}</b> · ${QUALITY[e.source_quality] || ''}${e.source_year ? ' · ' + e.source_year : ''}</div>
      <q>${esc(e.quote)}</q>
      <div class="meta">${!e.quote_found ? 'Absente de la page consultée : affirmation retirée.'
        : e.on_topic === false ? 'Hors sujet : la phrase existe, mais ne parle pas de cette fiche.'
        : e.quote_trimmed ? 'Citation coupée à ce que dit vraiment la page.' : 'Citation retrouvée mot pour mot.'}
        ${/^https?:/.test(e.url) ? ` · <a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">ouvrir</a>` : ''}</div>
    </li>`).join('');
  const n = a.evidence.length, sources = n
    ? `<details class="ask-fold"${n <= 2 ? ' open' : ''}><summary>${n} source${n > 1 ? 's' : ''} citée${n > 1 ? 's' : ''}</summary><ol class="ask-ev">${ev}</ol></details>` : '';
  /* the live search log folds into one line; it reopens on click */
  const log = msg.querySelector('.ask-log'), s = a.steps.length;
  const trace = s && log ? `<details class="ask-fold"><summary>${s} recherche${s > 1 ? 's' : ''} · ${(ms / 1000).toFixed(1)} s</summary><ol class="ask-log">${log.innerHTML}</ol></details>` : '';
  msg.classList.remove('pending');
  msg.innerHTML = `
    ${a.fallback ? `<p class="ask-err">Les archives externes sont fermées cette nuit. Voici ma vérification du ${new Date(a.checked_at).toLocaleDateString('fr-FR', {day:'numeric', month:'long'})} pour ${esc(a.fiche_id)}.</p>` : ''}
    <div class="ask-verdict">${seal(a.status, true, a.strength)}${a.fiche_id ? `<span class="meta">${esc(a.fiche_id)}</span>` : ''}</div>
    <p class="ask-a">${esc(a.answer)}</p>${overruled}${dates}${sources}${trace}
    <p class="meta">${a.cached ? 'Déjà vérifiée · ' + new Date(a.checked_at).toLocaleString('fr-FR') : 'Vérifié en ' + (ms / 1000).toFixed(1) + ' s'}${a.model ? ' · ' + esc(a.model.split('/').pop()) : ''}</p>`;
  if (a.fiche_id && S.scene === 'room') ping([a.fiche_id]);
  if (typeof noteAnswer === 'function') noteAnswer(a);   /* the table's notes (veranotes.js) learn it too */
}

/* An answer from PROOF's own data: no seal (nothing was checked online), the rows the engine found, and an offer to
   check the fiche online when that makes sense. */
function renderLocal(msg, a){
  const rows = (a.rows || []).map(r => `<li><span class="k">${esc(r.kind)}</span><span class="t">${esc(r.title)}${r.ids ? ` <span class="meta">${r.ids.map(esc).join(' · ')}</span>` : ''}</span><span class="v">${esc(r.impact)}${r.review ? `<small>${esc(r.review)}</small>` : ''}</span></li>`).join('');
  msg.innerHTML = `<span class="ask-src">Données du musée · sans recherche en ligne</span>
    ${a.text.map(p => `<p class="ask-a">${esc(p)}</p>`).join('')}
    ${rows ? `<ol class="ask-rows">${rows}</ol>` : ''}
    ${a.online ? `<div class="ask-sugg"><button type="button" class="chip">La fiche ${esc(a.online)} est-elle exacte ?</button></div>` : ''}`;
  if (a.ids?.length && S.scene === 'room') ping(a.ids);
  sfx.tick?.();
  thread.scrollTop = thread.scrollHeight;
}

/* ---- wiring ---- */
$('askForm').addEventListener('submit', e => { e.preventDefault(); if (askCtl) askCtl.abort(); else submitAsk(askQ.value); });
askQ.addEventListener('input', grow);
/* Enter sends, Shift+Enter makes a new line */
askQ.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing){ e.preventDefault(); if (!askCtl) submitAsk(askQ.value); } });
thread.addEventListener('click', e => { const b = e.target.closest('.chip'); if (b) submitAsk(b.textContent); });
$('askClose').onclick = closeAsk;
$('askReset').onclick = resetAsk;
fab.onclick = () => ask.hidden ? openAsk() : closeAsk();

/* a little automaton flies in and slips into the launcher, to show Vera can be asked (4 Dec, the user's choice).
   Once when the page opens and once on reaching the table; never under reduced motion or while the chat is open. */
const BOT_SVG = `<svg viewBox="0 0 40 48"><line class="b-ant" x1="20" y1="9" x2="20" y2="4"/><circle class="b-bulb" cx="20" cy="3.2" r="2.4"/>
  <rect class="b-ear" x="3" y="15" width="4" height="9" rx="2"/><rect class="b-ear" x="33" y="15" width="4" height="9" rx="2"/>
  <rect class="b-head" x="6" y="9" width="28" height="22" rx="8"/><rect class="b-visor" x="10" y="14" width="20" height="11" rx="5.5"/>
  <g class="b-eyes"><circle cx="16" cy="19.5" r="2.2"/><circle cx="24" cy="19.5" r="2.2"/></g>
  <path class="b-body" d="M12 33h16l-2 7h-12z"/><path class="b-jet" d="M16.5 41h7l-3.5 6z"/></svg>`;
const botPlayed = new Set();
function fabBot(when){
  if (botPlayed.has(when)) return; botPlayed.add(when);
  if (reduce || !ask.hidden || getComputedStyle(fab).opacity === '0') return;
  fab.querySelector('.fab-bot')?.remove();
  const b = document.createElement('span'); b.className = 'fab-bot'; b.setAttribute('aria-hidden', 'true'); b.innerHTML = BOT_SVG;
  b.addEventListener('animationend', e => {
    if (e.animationName !== 'botIn') return;
    b.remove(); fab.classList.add('bot-hit'); setTimeout(() => fab.classList.remove('bot-hit'), 900);
  });
  fab.append(b);
}
setTimeout(() => fabBot('load'), 1200);   /* after the launcher has faded in */
$('bAsk').onclick = () => openAsk();
/* "/" opens it from anywhere (outside text fields); Escape closes it before any other Escape action */
window.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !ask.hidden){ e.stopImmediatePropagation(); closeAsk(); return; }
  if (e.key === '/' && ask.hidden && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) && !e.metaKey && !e.ctrlKey && !e.altKey){
    e.preventDefault(); openAsk();
  }
}, true);

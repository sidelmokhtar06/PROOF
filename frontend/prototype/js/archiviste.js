/* PROOF Nocturne · "Demander à l'archiviste": the visitor asks Vera to check something online.
   First version of the agreed design (docs/HANDOFF.md §7): live search steps, one seal language
   (shape + word + colour, never colour alone), the code's verdict over the AI's. */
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
/* The first two are checked ahead of time (manage.py vera_precheck): instant, no AI call. */
const ASK_SUGG = [
  'La fiche M-07 est-elle exacte ?',
  'La fiche M-03 est-elle exacte ?',
  'La fiche M-14 peut-elle être vérifiée aujourd’hui ?',
];
const seal = (s, big, strength) => { const k = SEALS[s] || SEALS.not_found;
  const weak = strength === 'weak' ? '<small> · source faible</small>' : '';
  return `<span class="seal s-${k.c}${big ? ' big' : ''}${weak ? ' weak' : ''}"><i aria-hidden="true">${k.g}</i>${k.w}${weak}</span>`; };

let askCtl = null, askOpener = null;
const ask = $('ask'), askQ = $('askQ'), askLog = $('askLog'), askOut = $('askOut');
$('askSugg').innerHTML = ASK_SUGG.map(q => `<button type="button" class="chip">${esc(q)}</button>`).join('');

function openAsk(question){
  if (ask.hidden){ askOpener = document.activeElement; ask.hidden = false; }
  apiWarm();
  if (question){ askQ.value = question; }
  askQ.focus();
}
function closeAsk(){
  askCtl?.abort(); ask.hidden = true;
  askOpener?.focus?.(); askOpener = null;
}

function logLine(html, key){
  const li = document.createElement('li'); li.innerHTML = html; if (key) li.dataset.k = key;
  askLog.append(li); return li;
}

async function submitAsk(question){
  question = question.trim(); if (!question) return;
  askCtl?.abort(); const ctl = askCtl = new AbortController();
  const ficheId = (question.match(/\b([A-Z]-\d{2})\b/) || [])[1] || null;
  askLog.innerHTML = ''; askOut.innerHTML = ''; ask.classList.add('busy');
  const t0 = performance.now();
  try {
    const a = await askVera(question, {ficheId, signal:ctl.signal, onEvent: e => {
      if (e.type === 'thinking') logLine(e.turn === 1 ? 'Vera lit la question…' : 'Vera compare ce qu’elle a trouvé…');
      else if (e.type === 'provider_fallback') logLine('Gemini est indisponible. Vera essaie OpenRouter.');
      else if (e.type === 'search') logLine(`<b>${TOOL_NAME[e.tool] || e.tool}</b> · « ${esc(e.input)} » <span class="st">…</span>`, e.tool + '|' + e.input);
      else if (e.type === 'step'){
        const li = [...askLog.children].find(x => x.dataset.k === e.tool + '|' + e.input && !x.dataset.done);
        if (li){ li.dataset.done = 1; li.querySelector('.st').textContent = e.results ? `${e.results} résultat${e.results > 1 ? 's' : ''} · ${(e.ms / 1000).toFixed(1)} s` : 'rien'; }
      }
    }});
    if (ctl !== askCtl) return;
    renderAnswer(a, performance.now() - t0);
  } catch (e){
    if (ctl !== askCtl || e.code === 'cancelled') return;
    const msg = {offline:'Les archives externes sont fermées cette nuit : le serveur PROOF ne répond pas.',
                 vera_unavailable:'Les archives externes sont fermées cette nuit. Réessayez dans un moment.',
                 timeout:'Vera cherche trop longtemps. Réessayez avec une question plus précise.',
                 rate_limited:'Vera a beaucoup cherché ce soir. Réessayez dans un moment.',
                 not_found:'Cette fiche n’existe pas dans les archives.'}[e.code] || e.message || 'Erreur.';
    askOut.innerHTML = `<p class="ask-err">${esc(msg)}</p>`;
  } finally { if (ctl === askCtl) ask.classList.remove('busy'); }
}

function renderAnswer(a, ms){
  const k = SEALS[a.status] || SEALS.not_found;
  if (sfx[k.say]) sfx[k.say]();
  const overruled = a.model_status && a.model_status !== a.status
    ? `<p class="ask-over">Vera proposait ${seal(a.model_status)} Les preuves vérifiées ne suivent pas : ${seal(a.status)}</p>` : '';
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
  /* the live search log folds into one line under the answer; it reopens on click */
  const n = a.steps.length, trace = n && askLog.children.length
    ? `<details class="ask-trace"><summary>${n} recherche${n > 1 ? 's' : ''} · ${(ms / 1000).toFixed(1)} s</summary><ol class="ask-log">${askLog.innerHTML}</ol></details>` : '';
  askLog.innerHTML = ''; ask.classList.add('asked');
  askOut.innerHTML = `
    ${a.fallback ? `<p class="ask-err">Les archives externes sont fermées cette nuit. Voici la vérification du ${new Date(a.checked_at).toLocaleDateString('fr-FR', {day:'numeric', month:'long'})} pour ${esc(a.fiche_id)}.</p>` : ''}
    <div class="ask-verdict">${seal(a.status, true, a.strength)}${a.fiche_id ? `<span class="meta">${esc(a.fiche_id)}</span>` : ''}</div>
    <p class="ask-a">${esc(a.answer)}</p>${overruled}${dates}
    ${ev ? `<ol class="ask-ev">${ev}</ol>` : ''}
    ${trace}
    <p class="meta">${a.cached ? 'Déjà vérifiée · ' + new Date(a.checked_at).toLocaleString('fr-FR') : 'Vérifié en ' + (ms / 1000).toFixed(1) + ' s'}${a.model ? ' · ' + esc(a.model.split('/').pop()) : ''}</p>`;
  if (a.fiche_id && S.scene === 'room') ping([a.fiche_id]);
}

$('askForm').addEventListener('submit', e => { e.preventDefault(); submitAsk(askQ.value); });
$('askSugg').addEventListener('click', e => { const b = e.target.closest('.chip'); if (b){ askQ.value = b.textContent; submitAsk(b.textContent); } });
$('askClose').onclick = closeAsk;
$('bAsk').onclick = () => openAsk();
/* "/" opens it from anywhere (outside text fields); Escape closes it before any other Escape action */
window.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !ask.hidden){ e.stopImmediatePropagation(); closeAsk(); return; }
  if (e.key === '/' && ask.hidden && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) && !e.metaKey && !e.ctrlKey && !e.altKey){
    e.preventDefault(); openAsk();
  }
}, true);

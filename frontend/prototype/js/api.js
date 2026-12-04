/* PROOF Nocturne · Talking to the PROOF API. The page works without it; Vera's online checks need it. */
/* ============ api ============ */
/* ?api=https://your-api.example/api to point at a deployed backend. Locally: python manage.py runserver */
/* Deployed (Netlify): the Render API. Opened locally or from a file: the dev server. */
const API_BASE = (new URLSearchParams(location.search).get('api')
  || (['localhost', '127.0.0.1', ''].includes(location.hostname) ? 'http://localhost:8000/api' : 'https://proof-api-yvol.onrender.com/api')
).replace(/\/+$/, '');

/* A random id per visit: Vera's rate limit counts visits, not wifi networks (everyone at the event shares one). */
const VISIT_ID = (() => {
  const make = () => (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now());
  try { return sessionStorage.proofVisit ||= make(); } catch { return make(); }
})();

/* Opens the connection early (DNS, TCP, TLS) so the first question doesn't pay for it. Once per page. */
let apiWarmed = null;
function apiWarm(){
  apiWarmed ??= fetch(`${API_BASE}/scenarios/`, {cache:'no-store'}).then(r => r.ok, () => false);
  return apiWarmed;
}

/* askVera('Les dates de M-07 sont-elles exactes ?', {ficheId:'M-07', onEvent}) -> Promise<VeraAnswer>
   The answer streams in: onEvent gets {type:'thinking'|'search'|'step', ...} while Vera works, so the page
   can show each search as it happens. Rejects with {code, message}: offline, timeout, rate_limited,
   vera_unavailable, invalid_input, not_found. Shapes: docs/API_CONTRACT.md (VeraAnswer). */
/* The replay the table is showing: Vera checks the fiches as the visitor sees them (M-03 without its sources,
   M-14 labelled "Technologie existante"), never the untouched originals, so she can't contradict the table. */
const proofScenario = () => (typeof S !== 'undefined' && S && S.ds === 'clean') ? 'propre' : 'complet';

async function askVera(question, {ficheId = null, onEvent = () => {}, signal, timeout = 45000, scenario = proofScenario()} = {}){
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort('timeout'), timeout);
  signal?.addEventListener('abort', () => ctl.abort('cancel'));
  try {
    const res = await fetch(`${API_BASE}/vera/ask/`, {
      method:'POST', signal:ctl.signal,
      headers:{'Content-Type':'application/json', 'Accept':'application/x-ndjson', 'X-Proof-Visitor':VISIT_ID},
      body:JSON.stringify({question, fiche_id:ficheId, scenario}),
    });
    if (!res.ok){
      let body = {}; try { body = await res.json(); } catch {}
      throw body.error || {code: res.status === 429 ? 'rate_limited' : 'http_' + res.status, message: body.detail || res.statusText};
    }
    const reader = res.body.getReader(), dec = new TextDecoder();
    let buf = '';
    for (;;){
      const {value, done} = await reader.read();
      if (done) break;
      buf += dec.decode(value, {stream:true});
      let nl;
      while ((nl = buf.indexOf('\n')) >= 0){
        const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
        if (!line) continue;
        const ev = JSON.parse(line);
        if (ev.type === 'answer') return ev.answer;
        if (ev.type === 'error') throw ev.error;
        onEvent(ev);
      }
    }
    throw {code:'vera_unavailable', message:'The answer was cut off.'};
  } catch (e){
    if (ctl.signal.aborted) throw {code: ctl.signal.reason === 'cancel' ? 'cancelled' : 'timeout', message:'No answer in time.'};
    if (e instanceof TypeError) throw {code:'offline', message:'The PROOF API cannot be reached.'};
    throw e;
  } finally { clearTimeout(timer); }
}

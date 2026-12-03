/* PROOF Nocturne · Museum frame: ?return / ?embed parameters and the bridge to the national app. */
/* ============ museum frame: the threshold and the way back ============ */
/* The national app links here as ...index.html?return=<its URL>. Without it, "back" returns to the threshold. */
const params = new URLSearchParams(location.search);
const RETURN = params.get('return');
const LOW = params.get('quality') === 'low';   /* the national app's own quality flag: no second 3D scene */
/* ---- embed bridge: ?embed=1 inside the national app's iframe. Messages to the parent window:
   proof:ready  (page loaded) · proof:result (case closed) · proof:close (visitor leaves: Échap, M, buttons).
   Each carries the number: {type, version, result_key, original_value, current_value, status, findings, reviewed, closed}.
   The parent must check event.origin. ?origin=<museum origin> pins the target; otherwise the referrer's origin is used. ---- */
const EMBED = document.documentElement.classList.contains('embed') && window.parent !== window;
const PARENT = params.get('origin') || (() => { try { return new URL(document.referrer).origin; } catch(e){ return '*'; } })();
function toMuseum(kind){
  if (!EMBED) return;
  const c = compute();
  window.parent.postMessage({
    type: 'proof:' + kind, version: 1, result_key: 'salle_sante_fiches',
    original_value: ORIGINAL, current_value: c.current, status: c.status,
    findings: S.findings.length, reviewed: S.findings.filter(f => f.review.status !== 'pending').length, closed: !!S.closed,
  }, PARENT);
  if (kind === 'close') stopVoice();   /* the parent hides the iframe; Vera must not keep talking behind the museum */
}

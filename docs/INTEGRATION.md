# Branching PROOF into the Musée du Futur

For the person who owns the national app (https://nuitprincipalsupnum.netlify.app/, React + Vite + Tailwind). It covers one button, one React component and about 10 minutes of work. You don't need to change anything on the PROOF side.

## What the visitor sees

1. A **"Vérifier avec PROOF"** button sits next to the seal of Salle 1 (Médecine et santé humaine, "Sceau du Vivant · 17 fiches").
2. Clicking it opens PROOF full screen **on top of the museum**, in an iframe. The museum stays where it was, underneath.
3. The visitor investigates the number. **Échap**, **M** or "Retour à l'aile I" closes PROOF and brings them back to the same spot.
4. If they closed the case, the seal now reads **"17 fiches · vérifié par PROOF"**.

## 1. Add the component

Create `src/components/ProofOverlay.jsx`. `PROOF_URL` is already set to PROOF's deployed address.

```jsx
import { useEffect, useState } from 'react';

const PROOF_URL = 'https://proof-letscode.netlify.app/';
const PROOF_ORIGIN = new URL(PROOF_URL).origin;

/* Button + full-screen PROOF overlay. onResult receives {current_value, status, closed, ...}. */
export default function ProofOverlay({ onOpenChange, onResult }) {
  const [open, setOpen] = useState(false);

  useEffect(() => { onOpenChange?.(open); }, [open]);

  useEffect(() => {
    if (!open) return;
    const onMsg = (e) => {
      if (e.origin !== PROOF_ORIGIN || !e.data?.type?.startsWith('proof:')) return;   // only trust PROOF
      if (e.data.type === 'proof:result') onResult?.(e.data);
      if (e.data.type === 'proof:close') setOpen(false);
    };
    window.addEventListener('message', onMsg);
    return () => window.removeEventListener('message', onMsg);
  }, [open]);

  const src = `${PROOF_URL}?embed=1&origin=${encodeURIComponent(location.origin)}`;

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="rounded-full border border-cyan-300/40 px-4 py-1.5 text-sm text-cyan-100 hover:bg-cyan-400/10"
      >
        Vérifier avec PROOF
      </button>
      {open && (
        <iframe
          src={src}
          title="PROOF — vérification du nombre de fiches"
          allow="autoplay; fullscreen"
          className="fixed inset-0 z-[100] h-full w-full border-0 bg-[#070a10]"
        />
      )}
    </>
  );
}
```

## 2. Put it next to the Salle 1 seal

```jsx
const [proof, setProof] = useState(null);   // last result PROOF sent
const [proofOpen, setProofOpen] = useState(false);

<ProofOverlay onOpenChange={setProofOpen} onResult={setProof} />
{proof?.closed && proof.status === 'verified_by_checks' && (
  <span className="text-xs text-cyan-200">{proof.current_value} fiches · vérifié par PROOF</span>
)}
```

**Pause the museum's 3D while PROOF is open**, so two WebGL scenes don't run at once. Pass `proofOpen` down to `MuseumExperience`, which already has `frameloop={active ? 'always' : 'never'}`, so `active` becomes `active && !proofOpen`.

## Messages PROOF sends

Every message is sent to the parent window as `{type, version: 1, result_key, original_value, current_value, status, findings, reviewed, closed}`.

| `type` | When |
|---|---|
| `proof:ready` | the page has loaded |
| `proof:result` | the visitor closed the case |
| `proof:close` | the visitor leaves (Échap, M, a back button). Hide the iframe. |

`status` is one of `verified_by_checks`, `needs_attention`, `needs_info` or `inconclusive`. PROOF never says "true" or "false".

## What embed mode changes in PROOF

- It takes the museum's palette (graphite `#070a10`, cyan `#9fdcff`, violet `#8a6cff`).
- "Retour au musée" becomes "Retour à l'aile I" and closes the overlay instead of navigating away.
- The ambient music is off, so it doesn't clash with the museum's sound. Add `&music=1` to the URL to turn it on.
- Add `&quality=low` to the URL to skip PROOF's own 3D drawer on weak machines.

## Checklist

- [x] `PROOF_URL` points to the deployed PROOF (https://proof-letscode.netlify.app/).
- [ ] Clicking the button opens PROOF over the museum, and Échap closes it.
- [ ] After closing the case, the seal shows "17 fiches · vérifié par PROOF".
- [ ] The museum's 3D pauses while the overlay is open.
- [ ] Vera's voice plays (that's why the iframe has `allow="autoplay"`).

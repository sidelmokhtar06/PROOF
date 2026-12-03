/* PROOF Nocturne · Shared helpers and global state flags. */
/* ============ helpers ============ */
const $ = id => document.getElementById(id);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const now = () => new Date().toTimeString().slice(0,8);
let token = 0, gesture = false;
class Cancel extends Error {}
const live = t => { if (t !== token) throw new Cancel(); };
const sleep = (ms, t) => new Promise(r => setTimeout(r, reduce ? Math.min(ms, 60) : ms)).then(() => live(t));
let voiceOn = true, sfxOn = true, S;
const rec = id => S.records.find(r => r.id === id);

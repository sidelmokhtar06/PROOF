/* PROOF Nocturne · Toolbar controls. */
/* ============ controls ============ */
$('oFast').onclick = () => {
  audioInit(); addEvent('investigation_started', 'Enquête ouverte en accès direct');
  S.findings.forEach(f => { if (!f.found){ f.found = true; f.by = 'PROOF'; addEvent('clue_found', `${f.id} relevé par PROOF : ${esc(f.title)}`); } });
  S.reached = SCENES.indexOf('room'); S.dealt = false; updateCards();
  if (!S.findings.length){ go('room'); return; }
  go('recon');
};
$('caseGo').onclick = () => go('room');
$('rGo').onclick = () => go('verdict');
$('rReplay').onclick = () => { token++; const t = token; stopVoice(); ENTER.recon(t).catch(() => {}); };
function restart(){ token++; stopVoice(); init($('ds').value); go('open', {inter:false}); }
$('replay').onclick = restart;
$('ds').onchange = restart;
const vb = $('tVoice');
const paintVoice = () => { vb.innerHTML = ic(voiceOn ? 'vol' : 'mute') + (voiceOn ? 'Voix' : 'Voix coupée'); vb.setAttribute('aria-pressed', voiceOn); };
vb.onclick = () => { voiceOn = !voiceOn; paintVoice(); if (!voiceOn) stopVoice(); };
paintVoice();
$('tSfx').onclick = function(){ sfxOn = !sfxOn; this.setAttribute('aria-pressed', sfxOn); this.textContent = sfxOn ? 'Son' : 'Son coupé'; if (master) master.gain.value = sfxOn ? .5 : 0; };
let rz; window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { if (S.scene === 'room') layoutRoom(false); }, 150); });

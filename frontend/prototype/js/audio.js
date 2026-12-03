/* PROOF Nocturne · Sound effects, ambient music, voice and subtitles. */
/* ============ sound ============ */
let ac, master;
function audioInit(){
  gesture = true;
  if (ac){ if (ac.state === 'suspended') ac.resume(); return; }
  try { ac = new (window.AudioContext || window.webkitAudioContext)(); master = ac.createGain(); master.gain.value = sfxOn ? .5 : 0; master.connect(ac.destination); } catch(e){ ac = null; }
}
document.addEventListener('pointerdown', audioInit, {once:true});
function noise(dur){ const b = ac.createBuffer(1, Math.max(1, ac.sampleRate*dur|0), ac.sampleRate), x = b.getChannelData(0); for (let i=0;i<x.length;i++) x[i] = Math.random()*2-1; const s = ac.createBufferSource(); s.buffer = b; return s; }
function env(node, peak, dur, at){ const g = ac.createGain(), t = at ?? ac.currentTime; g.gain.setValueAtTime(0,t); g.gain.linearRampToValueAtTime(peak,t+.008); g.gain.exponentialRampToValueAtTime(.0001,t+dur); node.connect(g); g.connect(master); return t; }
const sfx = {
  tick(){ if(!ac) return; const n = noise(.03), f = ac.createBiquadFilter(); f.type='highpass'; f.frequency.value=3200; n.connect(f); env(f,.14,.03); n.start(); },
  deal(){ if(!ac) return; const n = noise(.12), f = ac.createBiquadFilter(); f.type='bandpass'; f.frequency.value=1800; f.Q.value=.8; n.connect(f); env(f,.08,.12); n.start(); },
  whoosh(){ if(!ac) return; const n = noise(.9), f = ac.createBiquadFilter(), t = ac.currentTime; f.type='bandpass'; f.Q.value=1.2; f.frequency.setValueAtTime(300,t); f.frequency.exponentialRampToValueAtTime(2400,t+.8); n.connect(f); env(f,.12,.9); n.start(); },
  hit(){ if(!ac) return; const o = ac.createOscillator(), t = ac.currentTime; o.type='sine'; o.frequency.setValueAtTime(220,t); o.frequency.exponentialRampToValueAtTime(55,t+.5); env(o,.5,.6); o.start(); o.stop(t+.7); const o2 = ac.createOscillator(); o2.frequency.value=880; env(o2,.06,.8); o2.start(); o2.stop(t+.9); },
  thud(){ if(!ac) return; const o = ac.createOscillator(), t = ac.currentTime; o.frequency.setValueAtTime(140,t); o.frequency.exponentialRampToValueAtTime(40,t+.2); env(o,.55,.25); o.start(); o.stop(t+.3); const n = noise(.06); env(n,.2,.06); n.start(); },
  chime(){ if(!ac) return; [523,659,784].forEach((fq,i) => { const o = ac.createOscillator(); o.frequency.value=fq; const t = env(o,.1,1.2,ac.currentTime+i*.12); o.start(t); o.stop(t+1.3); }); },
  buzz(){ if(!ac) return; const o = ac.createOscillator(); o.type='triangle'; o.frequency.value=130; env(o,.1,.2); o.start(); o.stop(ac.currentTime+.22); },
};

/* ============ optional ambient music ============ */
const ambienceAudio = $('ambienceAudio'), ambienceToggle = $('ambienceToggle'), ambienceVolume = $('ambienceVolume');
let ambienceOn = false, ambienceDucked = false;
function refreshAmbience(){
  const percent = Number(ambienceVolume.value);
  ambienceAudio.volume = ambienceOn ? (percent / 100) * (ambienceDucked ? .25 : 1) : 0;
  $('ambiencePercent').textContent = `${percent} %`;
  ambienceToggle.setAttribute('aria-pressed', ambienceOn);
  ambienceToggle.textContent = ambienceOn ? 'Couper la musique' : 'Activer la musique';
}
function setAmbienceDucked(ducked){
  ambienceDucked = ducked;
  refreshAmbience();
}
ambienceVolume.addEventListener('input', refreshAmbience);
ambienceToggle.addEventListener('click', async () => {
  if (ambienceOn){
    ambienceOn = false;
    ambienceAudio.pause();
    $('ambienceStatus').textContent = 'Désactivée.';
    refreshAmbience();
    return;
  }
  try {
    await ambienceAudio.play();
    ambienceOn = true;
    $('ambienceStatus').textContent = 'Activée. Le volume baisse pendant la narration.';
    refreshAmbience();
  } catch {
    ambienceOn = false;
    $('ambienceStatus').textContent = 'Lecture impossible. Vérifiez le fichier audio ou le navigateur.';
    refreshAmbience();
  }
});
refreshAmbience();

/* ============ voice + subtitles ============ */
let voice = null, typeIv = null, audioEl = null, lineId = 0, skipLine = null;
function pickVoice(){
  const vs = speechSynthesis.getVoices().filter(v => /^fr/i.test(v.lang)); if (!vs.length) return;
  const prefs = [/Google français/i,/Am[ée]lie/i,/Audrey/i,/Denise/i,/Vivienne/i,/Julie/i,/Marie/i,/Thomas/i];
  for (const p of prefs){ const v = vs.find(v => p.test(v.name)); if (v){ voice = v; return; } }
  voice = vs.find(v => /fr-FR/i.test(v.lang)) || vs[0];
}
if ('speechSynthesis' in window){ pickVoice(); speechSynthesis.onvoiceschanged = pickVoice; }
function stopVoice(){ if ('speechSynthesis' in window) speechSynthesis.cancel(); if (audioEl){ audioEl.pause(); audioEl = null; } setAmbienceDucked(false); }
function tts(text, done){
  if (!('speechSynthesis' in window)) return done();
  speechSynthesis.cancel();
  const parts = text.match(/[^.!?]+[.!?]*/g) || [text];
  parts.forEach((p, k) => { const u = new SpeechSynthesisUtterance(p.trim()); u.lang = 'fr-FR'; if (voice) u.voice = voice; u.rate = 1.0; u.pitch = .95; if (k === parts.length - 1) u.onend = done; u.onerror = done; speechSynthesis.speak(u); });
}
$('subin').onclick = () => skipLine && skipLine();
function say(key, t, voiced){
  const text = VERA[key] || key, my = ++lineId, speak = voiced !== false && voiceOn && gesture;
  return new Promise((resolve, reject) => {
    const sub = $('sub'), line = $('subline'); let i = 0, typed = false, spoken = !speak, done = false, readT;
    clearInterval(typeIv); stopVoice(); sub.classList.add('talking');
    const finish = () => {
      if (done) return; done = true; clearInterval(typeIv); clearTimeout(safety); clearTimeout(readT);
      if (my === lineId){ line.textContent = text; sub.classList.remove('talking'); skipLine = null; }
      setAmbienceDucked(false);
      t === token ? resolve() : reject(new Cancel());
    };
    const check = () => { if (typed && spoken) finish(); };
    typeIv = setInterval(() => {
      if (t !== token || my !== lineId){ finish(); return; }
      i += 2; line.textContent = text.slice(0, i);
      if (i >= text.length){ clearInterval(typeIv); typed = true; line.textContent = text; if (speak) check(); else readT = setTimeout(finish, reduce ? 0 : Math.min(2800, 700 + text.length * 18)); }
    }, reduce ? 1 : 24);
    const safety = setTimeout(finish, text.length * 95 + 3500);
    skipLine = () => { stopVoice(); finish(); };
    if (speak){
      setAmbienceDucked(true);
      const heard = () => { spoken = true; sub.classList.remove('talking'); check(); };
      if (AUDIO_BASE && VERA[key]){ audioEl = new Audio(AUDIO_BASE + key + '.mp3'); audioEl.onended = heard; audioEl.onerror = () => tts(text, heard); audioEl.play().catch(() => tts(text, heard)); }
      else tts(text, heard);
    }
  });
}
const sayFree = (k, v) => say(k, token, v).catch(() => {});

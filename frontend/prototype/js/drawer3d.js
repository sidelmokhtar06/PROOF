/* PROOF Nocturne · The 3D card drawer (three.js). */
/* ---- the drawer (three.js): a card catalogue; the Salle 1 drawer holds the fiches the number is counted from ---- */
const Drawer3D = (() => {
  const canvas = $('drawer3d');
  if (!window.THREE || LOW) return null;
  let renderer;
  try { renderer = new THREE.WebGLRenderer({canvas, antialias:true}); } catch(e){ return null; }
  const T = THREE;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.outputEncoding = T.sRGBEncoding; renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = .95;
  const scene = new T.Scene(); scene.background = new T.Color(0x0d0f12); scene.fog = new T.Fog(0x0d0f12, 4.5, 9);
  const cam = new T.PerspectiveCamera(30, 1, .05, 40);

  const metal = new T.MeshStandardMaterial({color:0x2e3238, metalness:.6, roughness:.45});
  const metalDark = new T.MeshStandardMaterial({color:0x1a1d21, metalness:.5, roughness:.65});
  const brass = new T.MeshStandardMaterial({color:0xa8865a, metalness:.85, roughness:.32});
  const box = (w, h, d, m, x, y, z, parent) => { const o = new T.Mesh(new T.BoxGeometry(w, h, d), m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; (parent || scene).add(o); return o; };
  const tex = (w, h, draw) => { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); const t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 8; return t; };

  // floor
  const floor = new T.Mesh(new T.PlaneGeometry(30, 30), new T.MeshStandardMaterial({color:0x101215, roughness:.95}));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -1.32; floor.receiveShadow = true; scene.add(floor);

  // cabinet: 3 x 3 drawers, the middle one is Salle 1 (Médecine); the six museum salles, plus reserves
  const DW = .64, DH = .40, GAP = .04, COLS = 3, ROWS = 3, DEPTH = 1.5;
  const CW = COLS * DW + (COLS + 1) * GAP, CH = ROWS * DH + (ROWS + 1) * GAP;
  const cab = new T.Group(); scene.add(cab);
  box(CW, CH, DEPTH, metalDark, 0, 0, -DEPTH / 2, cab);
  box(CW + .06, .04, DEPTH + .04, metal, 0, CH / 2 + .02, -DEPTH / 2, cab);      // top
  box(CW, .5, DEPTH, metalDark, 0, -CH / 2 - .25 - .02, -DEPTH / 2, cab);         // plinth to the floor
  const ROOMS = ['Technologie','Environnement','Espace','Société','Médecine','Énergie','Réserve A','Réserve B','Réserve C'];
  const NUM = {Médecine:1, Technologie:2, Environnement:3, Espace:4, Société:5, Énergie:6};
  const labelTex = (title, line) => tex(512, 176, (g, w, h) => {
    g.fillStyle = '#ece8dc'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#1c1f24'; g.font = '500 50px Sora, sans-serif'; g.fillText(title, 28, 72);
    if (line){ g.fillStyle = '#2c3036'; g.font = '400 42px Sora, sans-serif'; g.fillText(line, 28, 140); }
  });
  const fronts = {};
  ROOMS.forEach((room, i) => {
    const c = i % COLS, r = Math.floor(i / COLS), x = -CW / 2 + GAP + DW / 2 + c * (DW + GAP), y = CH / 2 - GAP - DH / 2 - r * (DH + GAP);
    const g = new T.Group(); g.position.set(x, y, 0); g.userData.room = room; cab.add(g);
    box(DW, DH, .04, metal, 0, 0, .02, g);
    const isOurs = room === 'Médecine';
    const lab = new T.Mesh(new T.PlaneGeometry(.30, .103), new T.MeshStandardMaterial({map:labelTex(room, NUM[room] ? 'Salle ' + NUM[room] + (isOurs ? ' · Aile PROOF' : '') : ''), roughness:.85}));
    lab.position.set(0, .07, .043); g.add(lab);
    box(.33, .012, .012, brass, 0, .07 + .058, .046, g); box(.33, .012, .012, brass, 0, .07 - .058, .046, g);
    box(.012, .128, .012, brass, -.165, .07, .046, g); box(.012, .128, .012, brass, .165, .07, .046, g);
    box(.16, .022, .03, brass, 0, -.1, .07, g); box(.018, .022, .05, brass, -.07, -.1, .05, g); box(.018, .022, .05, brass, .07, -.1, .05, g);
    fronts[room] = g;
  });

  // the Salle Santé drawer body, holding the cards
  const ours = fronts['Médecine'], IW = DW - .08, WALL = .26, LEN = 1.25;
  box(IW, .015, LEN, metalDark, 0, -DH / 2 + .03, -LEN / 2, ours);
  box(.012, WALL, LEN, metal, -IW / 2, -DH / 2 + .03 + WALL / 2, -LEN / 2, ours);
  box(.012, WALL, LEN, metal, IW / 2, -DH / 2 + .03 + WALL / 2, -LEN / 2, ours);
  box(IW, WALL, .012, metal, 0, -DH / 2 + .03 + WALL / 2, -LEN + .006, ours);
  const recs = dataset('demo');
  const CWD = IW - .05, CHT = .30, edge = new T.MeshStandardMaterial({color:0xd9d3c4, roughness:.95});
  recs.forEach((r, i) => {
    const out = false;
    const face = tex(512, 300, (g, w, h) => {
      g.fillStyle = out ? '#cdc6b5' : '#ebe6da'; g.fillRect(0, 0, w, h);
      g.fillStyle = 'rgba(28,25,37,.12)'; g.fillRect(0, 62, w, 2);
      g.fillStyle = '#1c1925'; g.font = '500 30px "IBM Plex Mono", monospace'; g.fillText(r.id, 22, 44);
      g.fillStyle = '#5f5969'; g.font = '400 24px Sora, sans-serif'; g.textAlign = 'right'; g.fillText(SHORT[r.f.niveau] || '—', w - 22, 42); g.textAlign = 'left';
      g.fillStyle = '#1c1925'; g.font = '400 30px Sora, sans-serif'; g.fillText(r.f.titre.length > 28 ? r.f.titre.slice(0, 27) + '…' : r.f.titre, 22, 112);
      g.font = '300 64px Sora, sans-serif'; g.fillText(yLabel(r.f.date), 22, 250);
    });
    const m = new T.Mesh(new T.BoxGeometry(CWD, CHT, .006), [edge, edge, edge, edge, new T.MeshStandardMaterial({map:face, roughness:.95}), edge]);
    const z = -.08 - i * ((LEN - .2) / recs.length);
    m.position.set((i % 3 - 1) * .004, -DH / 2 + .04 + CHT / 2 + (out ? -.025 : 0), z);
    m.rotation.x = -.10 + ((i * 7) % 5 - 2) * .012;
    m.castShadow = m.receiveShadow = true; ours.add(m);
  });

  // one lamp, warm, from the upper right
  scene.add(new T.HemisphereLight(0x8a93a0, 0x0d0f12, .10));
  const lamp = new T.SpotLight(0xffe6c2, 4.2, 9, .27, .6, 2);
  lamp.position.set(.7, 2.5, 2.1); lamp.target.position.set(0, -.05, .45); scene.add(lamp, lamp.target);
  lamp.castShadow = true; lamp.shadow.mapSize.set(2048, 2048); lamp.shadow.bias = -.0004; lamp.shadow.radius = 4;
  const fill = new T.DirectionalLight(0x8c96a6, .06); fill.position.set(-3, 1.5, 2); scene.add(fill);

  // camera paths
  const SHOTS = {
    start: {pos:[1.9, 1.55, 4.9], look:[0, -.12, .3], drawer:.45},
    rest:  {pos:[1.4, 1.3, 3.9], look:[0, -.16, .4], drawer:.78},
    dive:  {pos:[.04, 1.05, .95], look:[0, -.22, -.12], drawer:1.0},
  };
  const v = (a) => new T.Vector3(...a);
  const pickRay = new T.Raycaster();
  let cur = {pos:v(SHOTS.start.pos), look:v(SHOTS.start.look), drawer:SHOTS.start.drawer}, tween = null, running = false, w = 0, h = 0;
  const ease = t => 1 - Math.pow(1 - t, 4), easeInOut = t => t < .5 ? 8 * t ** 4 : 1 - Math.pow(-2 * t + 2, 4) / 2;
  function to(shot, ms, fn, done){
    const from = {pos:cur.pos.clone(), look:cur.look.clone(), drawer:cur.drawer}, t0 = performance.now();
    tween = now => {
      const k = reduce ? 1 : Math.min(1, (now - t0) / ms), e = fn(k);
      cur.pos.lerpVectors(from.pos, v(shot.pos), e); cur.look.lerpVectors(from.look, v(shot.look), e); cur.drawer = from.drawer + (shot.drawer - from.drawer) * e;
      if (k >= 1){ tween = null; done && done(); }
    };
  }
  function size(){
    const W = canvas.clientWidth, H = canvas.clientHeight; if (!W || !H) return;
    if (W === w && H === h) return; w = W; h = H;
    renderer.setSize(W, H, false); cam.aspect = W / H;
    if (W > 900) cam.setViewOffset(W, H, -W * .2, 0, W, H);          // scene to the right of the text
    else cam.setViewOffset(W, H, 0, -H * .2, W, H);                  // scene below the text
    cam.fov = W > 900 ? 27 : 38; cam.updateProjectionMatrix();
  }
  function frame(now){
    if (!running) return;
    size(); if (tween) tween(now);
    ours.position.z = cur.drawer; cam.position.copy(cur.pos); cam.lookAt(cur.look);
    renderer.render(scene, cam); requestAnimationFrame(frame);
  }
  return {
    show(){ cur = {pos:v(SHOTS.start.pos), look:v(SHOTS.start.look), drawer:SHOTS.start.drawer}; to(SHOTS.rest, 2600, ease);
            if (!running){ running = true; requestAnimationFrame(frame); } },
    open(done){ to(SHOTS.dive, 1500, easeInOut, done); },
    stop(){ running = false; },
    /* the museum salle number of the drawer under a screen point, 0 for a reserve, null for no drawer */
    pick(x, y){
      if (!running || !w) return null;
      const b = canvas.getBoundingClientRect();
      pickRay.setFromCamera(new T.Vector2((x - b.left) / b.width * 2 - 1, -((y - b.top) / b.height) * 2 + 1), cam);
      const [hit] = pickRay.intersectObject(cab, true);   /* only the nearest surface: the casing hides what is behind it */
      for (let o = hit && hit.object; o; o = o.parent) if (o.userData.room) return NUM[o.userData.room] || 0;
      return null;
    },
  };
})();

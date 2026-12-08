/**
 * keychain-studio.js
 * ─────────────────────────────────────────────────────────
 * Parametric 3D Keychain Maker for Pniktrix Studio.
 * Mobile-first, 100% client-side (ZERO backend needed).
 *
 * Updates in v4.0:
 *   1. 5 Print-Ready Fonts: Bubbly (Sophia Style), Modern Bold (Helvetiker),
 *      Impact Block, Tech Aero (Gentilis), Luxury (Optimer).
 *   2. Text Style Modes: Raised (Embossed +1.4mm), Flush Infill (Flat single surface),
 *      Engraved (Debossed -1.0mm).
 *   3. Decorative Charms / Icons (🌸 Flower, ❤️ Heart, ⭐ Star, 👑 Crown, 🐾 Paw, ⚡ Bolt, 🎵 Music)
 *      with custom charm filament color picker.
 *   4. Ultra-Tight Contour Base hugging both text & charm silhouettes (Sophia reference style).
 *   5. Robust font glyph curve parser without jagged saw-tooth tears.
 *   6. Seamless WhatsApp order flow with full specs & compact design code for desktop python app.
 *   7. Content protection (preventing client-side 3MF ripping or text copying).
 * ─────────────────────────────────────────────────────────
 */

const KeychainStudio = (() => {
  /* ── State ── */
  const state = {
    text:          '',          // Empty by default, placeholder shows "Add your name…"
    fontKey:       'bubbly',    // Bubbly style font
    shape:         'contour',   // Ultra-tight bubble contour
    textStyle:     'embossed',  // 'embossed' | 'flush' | 'engraved'
    baseColor:     '#FFFFFF',   // White base
    textColor:     '#F48FB1',   // Pink lettering
    charm:         'flower',    // Flower / Daisy charm
    charmColor:    '#FBC02D',   // Yellow
    holePos:       'left',      // 'left' | 'top' | 'right' | 'none'
    sizePreset:    'standard',  // 'compact' (55mm) | 'standard' (75mm) | 'large' (95mm)
    baseThickness: 3.2,         // mm
    textHeight:    1.4,         // mm protrusion above base
    price:         99,          // ₹99 fixed
  };

  const FONTS_DATA = {};
  let _scene, _camera, _renderer;
  let _container, _canvasWrap;
  let _baseMesh, _textMesh, _charmMesh, _ringMesh;
  let _isDragging = false;
  let _prevMouse = { x: 0, y: 0 };
  let _rot = { x: 0.32, y: -0.22 };
  let _targetRot = { x: 0.32, y: -0.22 };
  const _isMobile = typeof window !== 'undefined' && window.innerWidth < 768;
  let _zoom = _isMobile ? 100 : 85;
  let _targetZoom = _isMobile ? 100 : 85;
  let _animId = null;
  let _isInitialized = false;
  let _isInitializing = false;

  const FONT_URLS = {
    helvetiker: 'data/fonts/helvetiker_bold.typeface.json',
    bubbly:     'data/fonts/bubbly.typeface.json',
    impact:     'data/fonts/impact.typeface.json',
    gentilis:   'data/fonts/gentilis_bold.typeface.json',
    optimer:    'data/fonts/optimer_bold.typeface.json',
  };

  /* ══════════════════════════════════════════════════════════
     INITIALIZATION
  ══════════════════════════════════════════════════════════ */
  async function init(containerId) {
    if (_isInitialized || _isInitializing) return;
    _isInitializing = true;

    _container = document.getElementById(containerId);
    if (!_container) { _isInitializing = false; return; }

    _canvasWrap = _container.querySelector('.kc-3d-wrap') || document.getElementById('kc3dStage');
    if (!_canvasWrap) { _isInitializing = false; return; }

    if (typeof THREE === 'undefined') {
      _isInitializing = false;
      setTimeout(() => init(containerId), 200);
      return;
    }

    // Apply content protection
    _container.style.userSelect = 'none';
    _container.style.webkitUserSelect = 'none';
    _canvasWrap.addEventListener('contextmenu', e => e.preventDefault());
    _canvasWrap.addEventListener('dragstart', e => e.preventDefault());

    // Adapt camera zoom for mobile
    if (window.innerWidth < 600) {
      _zoom = 105;
      _targetZoom = 105;
    }

    _initThree();
    _bindUI();

    // Load default font & build 3D keychain
    await _loadFont(state.fontKey);
    _onResize();
    _rebuildMesh();

    _isInitialized = true;
    _isInitializing = false;
    _setupFirstTimeGlow();
    console.log('[KeychainStudio] Initialized successfully with text:', state.text);
  }

  async function _loadFont(key) {
    if (FONTS_DATA[key]) return FONTS_DATA[key];
    if (typeof window !== 'undefined' && window.PNIK_FONTS && window.PNIK_FONTS[key]) {
      FONTS_DATA[key] = window.PNIK_FONTS[key];
      return FONTS_DATA[key];
    }
    const url = FONT_URLS[key] || FONT_URLS['helvetiker'];
    try {
      const resp = await fetch(url);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const json = await resp.json();
      FONTS_DATA[key] = json;
      return json;
    } catch (err) {
      console.warn(`[KeychainStudio] Font load failed: ${key}`, err);
      if (key !== 'helvetiker') {
        if (FONTS_DATA['helvetiker']) return FONTS_DATA['helvetiker'];
        return _loadFont('helvetiker');
      }
      return null;
    }
  }

  /* ══════════════════════════════════════════════════════════
     THREE.JS 3D SCENE SETUP
  ══════════════════════════════════════════════════════════ */
  function _initThree() {
    const W = _canvasWrap.clientWidth || 360;
    const H = _canvasWrap.clientHeight || 280;

    _scene = new THREE.Scene();
    _scene.background = new THREE.Color(0x131418);

    // Camera
    _camera = new THREE.PerspectiveCamera(40, W / H, 1, 1000);
    _camera.position.set(0, 0, _zoom);

    // Renderer
    _renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    _renderer.setSize(W, H);
    _renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    _renderer.shadowMap.enabled = true;
    _renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    _canvasWrap.innerHTML = '';
    _canvasWrap.appendChild(_renderer.domElement);

    // Studio Lighting
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.75);
    _scene.add(ambientLight);

    const keyLight = new THREE.DirectionalLight(0xffffff, 0.95);
    keyLight.position.set(45, 65, 75);
    keyLight.castShadow = true;
    _scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xd4af37, 0.45);
    fillLight.position.set(-50, -30, 45);
    _scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0xffffff, 0.55);
    rimLight.position.set(0, -60, -40);
    _scene.add(rimLight);

    // Shadow plane
    const shadowGeo = new THREE.PlaneGeometry(280, 280);
    const shadowMat = new THREE.ShadowMaterial({ opacity: 0.35 });
    const shadowPlane = new THREE.Mesh(shadowGeo, shadowMat);
    shadowPlane.position.z = -5;
    shadowPlane.receiveShadow = true;
    _scene.add(shadowPlane);

    // Touch and mouse orbit
    _bindControls(_canvasWrap);

    // Animation Loop
    _animate();

    window.addEventListener('resize', _onResize);
    window.addEventListener('orientationchange', () => {
      setTimeout(_onResize, 300);
    });
    if ('ResizeObserver' in window) {
      const ro = new ResizeObserver(() => _onResize());
      ro.observe(_canvasWrap);
    }
  }

  function _onResize() {
    if (!_canvasWrap || !_renderer || !_camera) return;
    const W = _canvasWrap.clientWidth;
    const H = _canvasWrap.clientHeight;
    if (!W || !H) return;
    _camera.aspect = W / H;
    _camera.updateProjectionMatrix();
    _renderer.setSize(W, H);
  }

  function _bindControls(dom) {
    dom.style.touchAction = 'none';

    dom.addEventListener('pointerdown', e => {
      _isDragging = true;
      _prevMouse = { x: e.clientX, y: e.clientY };
      dom.setPointerCapture?.(e.pointerId);
    });

    dom.addEventListener('pointermove', e => {
      if (!_isDragging) return;
      const dx = e.clientX - _prevMouse.x;
      const dy = e.clientY - _prevMouse.y;
      _targetRot.y += dx * 0.012;
      _targetRot.x += dy * 0.012;
      _targetRot.x = Math.max(-0.6, Math.min(1.2, _targetRot.x));
      _prevMouse = { x: e.clientX, y: e.clientY };
    });

    const stopDrag = () => { _isDragging = false; };
    dom.addEventListener('pointerup', stopDrag);
    dom.addEventListener('pointercancel', stopDrag);

    // Mouse wheel zoom
    dom.addEventListener('wheel', e => {
      e.preventDefault();
      _targetZoom += e.deltaY * 0.05;
      _targetZoom = Math.max(45, Math.min(160, _targetZoom));
    }, { passive: false });

    // Touch pinch zoom
    let startDist = 0;
    dom.addEventListener('touchstart', e => {
      if (e.touches.length === 2) {
        startDist = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY
        );
      }
    }, { passive: true });

    dom.addEventListener('touchmove', e => {
      if (e.touches.length === 2) {
        const dist = Math.hypot(
          e.touches[0].clientX - e.touches[1].clientX,
          e.touches[0].clientY - e.touches[1].clientY
        );
        const diff = (startDist - dist) * 0.25;
        _targetZoom = Math.max(45, Math.min(160, _targetZoom + diff));
        startDist = dist;
      }
    }, { passive: true });
  }

  function _animate() {
    _animId = requestAnimationFrame(_animate);

    _rot.x += (_targetRot.x - _rot.x) * 0.10;
    _rot.y += (_targetRot.y - _rot.y) * 0.10;
    _zoom  += (_targetZoom - _zoom) * 0.12;

    const r = _zoom;
    _camera.position.x = r * Math.sin(_rot.y) * Math.cos(_rot.x);
    _camera.position.y = -r * Math.sin(_rot.x);
    _camera.position.z = r * Math.cos(_rot.y) * Math.cos(_rot.x);
    _camera.lookAt(0, 0, state.baseThickness * 0.5);

    _renderer.render(_scene, _camera);
  }

  /* ══════════════════════════════════════════════════════════
     1:1 PARAMETRIC 2D GEOMETRY ENGINE (MATCHES keychain_app.py)
  ══════════════════════════════════════════════════════════ */
  function _cleanPolygonPoints(poly) {
    const pts = poly.slice();
    while (pts.length > 2) {
      const dx = pts[0][0] - pts[pts.length - 1][0];
      const dy = pts[0][1] - pts[pts.length - 1][1];
      if (dx * dx + dy * dy < 1e-8) pts.pop();
      else break;
    }
    const res = [];
    for (const p of pts) {
      if (!res.length) {
        res.push([p[0], p[1]]);
      } else {
        const last = res[res.length - 1];
        const dx = p[0] - last[0];
        const dy = p[1] - last[1];
        if (dx * dx + dy * dy > 1e-8) res.push([p[0], p[1]]);
      }
    }
    return res;
  }

  function _polygonSignedArea(pts) {
    const n = pts.length;
    if (n < 3) return 0;
    let area = 0;
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      area += pts[i][0] * pts[j][1] - pts[j][0] * pts[i][1];
    }
    return area * 0.5;
  }

  function _isPointInPolygon(px, py, poly) {
    let inside = false;
    const n = poly.length;
    for (let i = 0, j = n - 1; i < n; j = i++) {
      const xi = poly[i][0], yi = poly[i][1];
      const xj = poly[j][0], yj = poly[j][1];
      if (((yi > py) !== (yj > py)) && (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi)) {
        inside = !inside;
      }
    }
    return inside;
  }

  function _parseGlyphContours(glyph, scale, cursorX, curveSteps = 14) {
    if (!glyph || !glyph.o || !glyph.o.trim()) return [];
    const parts = glyph.o.trim().split(/\s+/);
    const contours = [];
    let currentPts = [];
    let curr = [0, 0];
    let i = 0;

    while (i < parts.length) {
      const cmd = parts[i++];
      if (cmd === 'm') {
        if (currentPts.length > 2) contours.push(_cleanPolygonPoints(currentPts));
        curr = [parseFloat(parts[i]) * scale + cursorX, parseFloat(parts[i + 1]) * scale];
        i += 2;
        currentPts = [curr];
      } else if (cmd === 'l') {
        curr = [parseFloat(parts[i]) * scale + cursorX, parseFloat(parts[i + 1]) * scale];
        i += 2;
        currentPts.push(curr);
      } else if (cmd === 'q') {
        const endX = parseFloat(parts[i]) * scale + cursorX;
        const endY = parseFloat(parts[i + 1]) * scale;
        const cpX  = parseFloat(parts[i + 2]) * scale + cursorX;
        const cpY  = parseFloat(parts[i + 3]) * scale;
        i += 4;
        for (let step = 1; step <= curveSteps; step++) {
          const t = step / curveSteps;
          const mt = 1 - t;
          currentPts.push([
            mt * mt * curr[0] + 2 * mt * t * cpX + t * t * endX,
            mt * mt * curr[1] + 2 * mt * t * cpY + t * t * endY,
          ]);
        }
        curr = [endX, endY];
      } else if (cmd === 'b') {
        const endX  = parseFloat(parts[i]) * scale + cursorX;
        const endY  = parseFloat(parts[i + 1]) * scale;
        const cp1X  = parseFloat(parts[i + 2]) * scale + cursorX;
        const cp1Y  = parseFloat(parts[i + 3]) * scale;
        const cp2X  = parseFloat(parts[i + 4]) * scale + cursorX;
        const cp2Y  = parseFloat(parts[i + 5]) * scale;
        i += 6;
        for (let step = 1; step <= curveSteps; step++) {
          const t = step / curveSteps;
          const mt = 1 - t;
          currentPts.push([
            mt * mt * mt * curr[0] + 3 * mt * mt * t * cp1X + 3 * mt * t * t * cp2X + t * t * t * endX,
            mt * mt * mt * curr[1] + 3 * mt * mt * t * cp1Y + 3 * mt * t * t * cp2Y + t * t * t * endY,
          ]);
        }
        curr = [endX, endY];
      }
    }
    if (currentPts.length > 2) contours.push(_cleanPolygonPoints(currentPts));

    const valid = contours
      .map(c => ({ pts: c, area: Math.abs(_polygonSignedArea(c)) }))
      .filter(o => o.pts.length >= 3 && o.area > 1e-8)
      .sort((a, b) => b.area - a.area)
      .map(o => o.pts);

    const parents = new Array(valid.length).fill(-1);
    const depths  = new Array(valid.length).fill(0);
    for (let idx = 0; idx < valid.length; idx++) {
      const pt = valid[idx][0];
      for (let j = idx - 1; j >= 0; j--) {
        if (_isPointInPolygon(pt[0], pt[1], valid[j])) {
          parents[idx] = j;
          depths[idx] = depths[j] + 1;
          break;
        }
      }
    }

    const shapes = [];
    const outerMap = {};
    for (let idx = 0; idx < valid.length; idx++) {
      if (depths[idx] % 2 === 0) {
        const entry = { outer: valid[idx], holes: [] };
        outerMap[idx] = entry;
        shapes.push(entry);
      } else {
        const p = parents[idx];
        if (outerMap[p]) outerMap[p].holes.push(valid[idx]);
      }
    }
    return shapes;
  }

  /* ── Decorative Charm 2D Shape Generator (Matches Python) ── */
  function _getCharmPolygons(charmType, size = 13.0) {
    if (!charmType || charmType === 'none') return [];
    const polys = [];

    if (charmType === 'flower') {
      const nPetals = 5;
      const steps = 120;
      const pts = [];
      for (let i = 0; i < steps; i++) {
        const theta = 2 * Math.PI * (i / steps);
        const wave = Math.pow(Math.abs(Math.cos(nPetals * theta * 0.5)), 0.55);
        const r = size * (0.24 + 0.30 * wave);
        pts.push([r * Math.cos(theta), r * Math.sin(theta)]);
      }
      const hole = [];
      const rHole = size * 0.14;
      for (let i = 0; i < 24; i++) {
        const a = -2 * Math.PI * (i / 24);
        hole.push([rHole * Math.cos(a), rHole * Math.sin(a)]);
      }
      polys.push({ outer: _cleanPolygonPoints(pts), holes: [_cleanPolygonPoints(hole)] });
    } else if (charmType === 'heart') {
      const steps = 56;
      const scale = size / 32.0;
      const pts = [];
      for (let i = 0; i < steps; i++) {
        const t = 2 * Math.PI * (i / steps);
        const x = 16 * Math.pow(Math.sin(t), 3) * scale;
        const y = (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) * scale;
        pts.push([x, y]);
      }
      polys.push({ outer: _cleanPolygonPoints(pts), holes: [] });
    } else if (charmType === 'star') {
      const raw = [];
      const rOut = size * 0.54;
      const rIn = size * 0.25;
      for (let i = 0; i < 10; i++) {
        const r = i % 2 === 0 ? rOut : rIn;
        const a = Math.PI * 0.5 + 2 * Math.PI * (i / 10);
        raw.push([r * Math.cos(a), r * Math.sin(a)]);
      }
      const pts = [];
      for (let i = 0; i < raw.length; i++) {
        const p0 = raw[i], p1 = raw[(i + 1) % raw.length];
        pts.push([0.80 * p0[0] + 0.20 * p1[0], 0.80 * p0[1] + 0.20 * p1[1]]);
        pts.push([0.20 * p0[0] + 0.80 * p1[0], 0.20 * p0[1] + 0.80 * p1[1]]);
      }
      polys.push({ outer: _cleanPolygonPoints(pts), holes: [] });
    } else if (charmType === 'crown') {
      const w = size * 0.52, h = size * 0.44;
      const raw = [
        [-w * 0.85, -h * 0.75], [-w * 1.0, h * 0.45], [-w * 0.42, -h * 0.05],
        [0, h * 0.85], [w * 0.42, -h * 0.05], [w * 1.0, h * 0.45], [w * 0.85, -h * 0.75],
      ];
      const pts = [];
      for (let i = 0; i < raw.length; i++) {
        const p0 = raw[i], p1 = raw[(i + 1) % raw.length];
        pts.push([0.82 * p0[0] + 0.18 * p1[0], 0.82 * p0[1] + 0.18 * p1[1]]);
        pts.push([0.18 * p0[0] + 0.82 * p1[0], 0.18 * p0[1] + 0.82 * p1[1]]);
      }
      polys.push({ outer: _cleanPolygonPoints(pts), holes: [] });
    } else if (charmType === 'paw') {
      const pts = [];
      for (let i = 0; i < 36; i++) {
        const a = 2 * Math.PI * (i / 36);
        const rx = size * 0.30 * (1.0 - 0.15 * Math.sin(a));
        const ry = size * 0.23;
        pts.push([rx * Math.cos(a), -size * 0.16 + ry * Math.sin(a) - size * 0.03 * Math.cos(2 * a)]);
      }
      polys.push({ outer: _cleanPolygonPoints(pts), holes: [] });
      const toes = [
        [-size * 0.34, size * 0.12, size * 0.11, size * 0.14,  0.35],
        [-size * 0.12, size * 0.28, size * 0.11, size * 0.15,  0.12],
        [ size * 0.12, size * 0.28, size * 0.11, size * 0.15, -0.12],
        [ size * 0.34, size * 0.12, size * 0.11, size * 0.14, -0.35],
      ];
      for (const [tx, ty, rx, ry, rot] of toes) {
        const tpts = [];
        const ca = Math.cos(rot), sa = Math.sin(rot);
        for (let i = 0; i < 20; i++) {
          const a = 2 * Math.PI * (i / 20);
          const lx = rx * Math.cos(a), ly = ry * Math.sin(a);
          tpts.push([tx + lx * ca - ly * sa, ty + lx * sa + ly * ca]);
        }
        polys.push({ outer: _cleanPolygonPoints(tpts), holes: [] });
      }
    } else if (charmType === 'bolt') {
      const s = size * 0.48;
      const pts = [
        [s * 0.25, s * 1.05], [-s * 0.85, -s * 0.05], [-s * 0.05, -s * 0.05],
        [-s * 0.35, -s * 1.05], [s * 0.85, s * 0.05], [s * 0.05, s * 0.05]
      ];
      polys.push({ outer: _cleanPolygonPoints(pts), holes: [] });
    } else if (charmType === 'music') {
      const s = size * 0.45;
      const ca = Math.cos(0.4), sa = Math.sin(0.4);
      for (const [cxh, cyh] of [[-s * 0.48, -s * 0.58], [s * 0.48, -s * 0.42]]) {
        const hpts = [];
        for (let i = 0; i < 20; i++) {
          const a = 2 * Math.PI * (i / 20);
          const lx = s * 0.34 * Math.cos(a), ly = s * 0.25 * Math.sin(a);
          hpts.push([cxh + lx * ca - ly * sa, cyh + lx * sa + ly * ca]);
        }
        polys.push({ outer: _cleanPolygonPoints(hpts), holes: [] });
      }
      const beam = [
        [-s * 0.28, -s * 0.55], [-s * 0.28, s * 0.72], [s * 0.74, s * 0.92],
        [s * 0.74, -s * 0.38], [s * 0.56, -s * 0.38], [s * 0.56, s * 0.64],
        [-s * 0.10, s * 0.50], [-s * 0.10, -s * 0.55]
      ];
      polys.push({ outer: _cleanPolygonPoints(beam), holes: [] });
    }
    return polys;
  }

  /* ── 2D Exact EDT + Separable Gaussian + Marching Squares (Matches Python) ── */
  function _edt1d(f, n, v, z, d) {
    let k = 0;
    v[0] = 0;
    z[0] = -1e30;
    z[1] = 1e30;
    for (let q = 1; q < n; q++) {
      let s;
      while (true) {
        const r = v[k];
        s = ((f[q] + q * q) - (f[r] + r * r)) / (2 * (q - r));
        if (s <= z[k]) {
          k--;
          if (k < 0) { k = 0; break; }
        } else {
          break;
        }
      }
      k++;
      v[k] = q;
      z[k] = s;
      z[k + 1] = 1e30;
    }
    k = 0;
    for (let q = 0; q < n; q++) {
      while (z[k + 1] < q) k++;
      const dx = q - v[k];
      d[q] = dx * dx + f[v[k]];
    }
  }

  function _computeEDT2D(maskBin, W, H, targetVal) {
    const INF = 1e12;
    const grid = new Float32Array(W * H);
    for (let i = 0; i < W * H; i++) {
      grid[i] = maskBin[i] === targetVal ? 0 : INF;
    }
    const maxDim = Math.max(W, H);
    const f = new Float32Array(maxDim);
    const d = new Float32Array(maxDim);
    const v = new Int32Array(maxDim);
    const z = new Float32Array(maxDim + 1);

    for (let x = 0; x < W; x++) {
      for (let y = 0; y < H; y++) f[y] = grid[y * W + x];
      _edt1d(f, H, v, z, d);
      for (let y = 0; y < H; y++) grid[y * W + x] = d[y];
    }
    for (let y = 0; y < H; y++) {
      const rowOff = y * W;
      for (let x = 0; x < W; x++) f[x] = grid[rowOff + x];
      _edt1d(f, W, v, z, d);
      for (let x = 0; x < W; x++) grid[rowOff + x] = Math.sqrt(d[x]);
    }
    return grid;
  }

  function _gaussianBlur2D(src, W, H, sigma) {
    const radius = Math.ceil(sigma * 3);
    const kLen = radius * 2 + 1;
    const kernel = new Float32Array(kLen);
    let sum = 0;
    for (let i = -radius; i <= radius; i++) {
      const w = Math.exp(-(i * i) / (2 * sigma * sigma));
      kernel[i + radius] = w;
      sum += w;
    }
    for (let i = 0; i < kLen; i++) kernel[i] /= sum;

    const tmp = new Float32Array(W * H);
    const dst = new Float32Array(W * H);

    for (let y = 0; y < H; y++) {
      const rowOff = y * W;
      for (let x = 0; x < W; x++) {
        let acc = 0;
        for (let k = -radius; k <= radius; k++) {
          const sx = x + k < 0 ? 0 : (x + k >= W ? W - 1 : x + k);
          acc += src[rowOff + sx] * kernel[k + radius];
        }
        tmp[rowOff + x] = acc;
      }
    }
    for (let y = 0; y < H; y++) {
      const rowOff = y * W;
      for (let x = 0; x < W; x++) {
        let acc = 0;
        for (let k = -radius; k <= radius; k++) {
          const sy = y + k < 0 ? 0 : (y + k >= H ? H - 1 : y + k);
          acc += tmp[sy * W + x] * kernel[k + radius];
        }
        dst[rowOff + x] = acc;
      }
    }
    return dst;
  }

  function _marchingSquaresContour(sdf, W, H, level = 0.0) {
    const SEG_TABLE = [
      [], [[3, 2]], [[2, 1]], [[3, 1]],
      [[1, 0]], [[3, 0], [1, 2]], [[2, 0]], [[3, 0]],
      [[0, 3]], [[0, 2]], [[0, 1], [2, 3]], [[0, 1]],
      [[1, 3]], [[1, 2]], [[2, 3]], []
    ];
    const interp = (x1, y1, v1, x2, y2, v2) => {
      const dv = v2 - v1;
      let t = Math.abs(dv) < 1e-9 ? 0.5 : (level - v1) / dv;
      if (t < 0) t = 0; else if (t > 1) t = 1;
      return [x1 + t * (x2 - x1), y1 + t * (y2 - y1)];
    };

    const adj = new Map();
    for (let y = 0; y < H - 1; y++) {
      const r0 = y * W, r1 = (y + 1) * W;
      for (let x = 0; x < W - 1; x++) {
        const vTL = sdf[r0 + x], vTR = sdf[r0 + x + 1];
        const vBR = sdf[r1 + x + 1], vBL = sdf[r1 + x];
        const idx = ((vTL <= level ? 8 : 0) |
                     (vTR <= level ? 4 : 0) |
                     (vBR <= level ? 2 : 0) |
                     (vBL <= level ? 1 : 0));
        if (idx === 0 || idx === 15) continue;
        const segs = SEG_TABLE[idx];
        const edgePt = {}, edgeKey = {};
        for (const [eIn, eOut] of segs) {
          for (const e of [eIn, eOut]) {
            if (edgePt[e] === undefined) {
              if (e === 0) {
                edgePt[e] = interp(x, y, vTL, x + 1, y, vTR);
                edgeKey[e] = `0_${x}_${y}`;
              } else if (e === 1) {
                edgePt[e] = interp(x + 1, y, vTR, x + 1, y + 1, vBR);
                edgeKey[e] = `1_${x + 1}_${y}`;
              } else if (e === 2) {
                edgePt[e] = interp(x, y + 1, vBL, x + 1, y + 1, vBR);
                edgeKey[e] = `0_${x}_${y + 1}`;
              } else {
                edgePt[e] = interp(x, y, vTL, x, y + 1, vBL);
                edgeKey[e] = `1_${x}_${y}`;
              }
            }
          }
          adj.set(edgeKey[eIn], [edgeKey[eOut], edgePt[eIn]]);
        }
      }
    }

    const loops = [];
    const visited = new Set();
    for (const startK of adj.keys()) {
      if (visited.has(startK)) continue;
      const pts = [];
      let currK = startK;
      while (adj.has(currK) && !visited.has(currK)) {
        visited.add(currK);
        const [nxtK, pIn] = adj.get(currK);
        pts.push(pIn);
        currK = nxtK;
      }
      if (pts.length >= 3) loops.push(pts);
    }
    return loops;
  }

  function _chaikinSmooth(pts, passes = 2) {
    let res = pts.slice();
    for (let p = 0; p < passes; p++) {
      const nxt = [];
      const n = res.length;
      for (let i = 0; i < n; i++) {
        const p0 = res[i], p1 = res[(i + 1) % n];
        nxt.push([0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]]);
        nxt.push([0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]]);
      }
      res = nxt;
    }
    return res;
  }

  function _rdpSimplify(pts, eps) {
    if (pts.length <= 3) return pts;
    const perp = (p, a, b) => {
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const d2 = dx * dx + dy * dy;
      if (d2 < 1e-12) return Math.hypot(p[0] - a[0], p[1] - a[1]);
      const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d2));
      return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
    };
    const rdpOpen = (arr) => {
      if (arr.length <= 2) return arr;
      let dmax = 0, idx = 0;
      for (let i = 1; i < arr.length - 1; i++) {
        const d = perp(arr[i], arr[0], arr[arr.length - 1]);
        if (d > dmax) { dmax = d; idx = i; }
      }
      if (dmax > eps) {
        const r1 = rdpOpen(arr.slice(0, idx + 1));
        const r2 = rdpOpen(arr.slice(idx));
        return r1.slice(0, -1).concat(r2);
      }
      return [arr[0], arr[arr.length - 1]];
    };
    const p0 = pts[0];
    let farI = 1, farD = -1;
    for (let i = 1; i < pts.length; i++) {
      const d = (pts[i][0] - p0[0]) ** 2 + (pts[i][1] - p0[1]) ** 2;
      if (d > farD) { farD = d; farI = i; }
    }
    const r1 = rdpOpen(pts.slice(0, farI + 1));
    const r2 = rdpOpen(pts.slice(farI).concat([p0]));
    return r1.slice(0, -1).concat(r2.slice(0, -1));
  }

  function _buildSmoothContourBase(allShapes, holePos, combMinX, combMaxX, combMinY, combMaxY) {
    const totalW = combMaxX - combMinX;
    const totalH = combMaxY - combMinY;
    const midX = (combMinX + combMaxX) * 0.5;
    const midY = (combMinY + combMaxY) * 0.5;

    const PPM = 12.0;
    const padMm = 16.0;
    const gridW = Math.ceil((totalW + padMm * 2) * PPM);
    const gridH = Math.ceil((totalH + padMm * 2) * PPM);

    const canvas = document.createElement('canvas');
    canvas.width = gridW;
    canvas.height = gridH;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, gridW, gridH);

    const toPx = (x, y) => [
      (x - midX + totalW * 0.5 + padMm) * PPM,
      gridH * 0.5 - (y - midY) * PPM,
    ];

    ctx.fillStyle = '#ffffff';
    for (const s of allShapes) {
      if (s.outer.length < 3) continue;
      ctx.beginPath();
      s.outer.forEach((p, idx) => {
        const [px, py] = toPx(p[0], p[1]);
        if (idx === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      });
      ctx.closePath();
      ctx.fill();
    }

    const spineH = Math.min(totalH * 0.28, 2.2);
    const [, ySp0] = toPx(combMinX, midY + spineH * 0.5);
    const [, ySp1] = toPx(combMinX, midY - spineH * 0.5);
    const [xSp0] = toPx(combMinX + 2.0, midY);
    const [xSp1] = toPx(combMaxX - 2.0, midY);
    if (xSp1 > xSp0) {
      ctx.fillRect(xSp0, Math.min(ySp0, ySp1), xSp1 - xSp0, Math.abs(ySp1 - ySp0));
    }

    const holeR = 2.2;
    let loopX = null, loopY = null;
    ctx.strokeStyle = '#ffffff';
    ctx.lineCap = 'round';
    ctx.lineWidth = 3.8 * PPM;

    const drawLoop = (lx, ly, bx, by) => {
      const [plx, ply] = toPx(lx, ly);
      const [pbx, pby] = toPx(bx, by);
      ctx.beginPath();
      ctx.arc(plx, ply, 2.8 * PPM, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(plx, ply);
      ctx.lineTo(pbx, pby);
      ctx.stroke();
    };

    if (holePos === 'left') {
      loopX = combMinX - 4.2; loopY = midY;
      drawLoop(loopX, loopY, combMinX + 2.0, midY);
    } else if (holePos === 'right') {
      loopX = combMaxX + 4.2; loopY = midY;
      drawLoop(loopX, loopY, combMaxX - 2.0, midY);
    } else if (holePos === 'top') {
      let localMaxY = -Infinity;
      for (const s of allShapes) {
        for (const p of s.outer) {
          if (Math.abs(p[0] - midX) <= 9.0 && p[1] > localMaxY) localMaxY = p[1];
        }
      }
      if (localMaxY === -Infinity) localMaxY = combMaxY;
      loopX = midX; loopY = localMaxY + 4.2;
      drawLoop(loopX, loopY, midX, midY);
    }

    const imgData = ctx.getImageData(0, 0, gridW, gridH).data;
    const maskBin = new Uint8Array(gridW * gridH);
    for (let i = 0; i < gridW * gridH; i++) {
      maskBin[i] = imgData[i * 4] > 127 ? 1 : 0;
    }

    const distOut = _computeEDT2D(maskBin, gridW, gridH, 1);
    const distIn  = _computeEDT2D(maskBin, gridW, gridH, 0);
    const offsetMm = 2.5;
    const sdfOffset = new Float32Array(gridW * gridH);
    for (let i = 0; i < gridW * gridH; i++) {
      sdfOffset[i] = (distOut[i] - distIn[i]) / PPM - offsetMm;
    }

    const sdfSmooth = _gaussianBlur2D(sdfOffset, gridW, gridH, 0.95 * PPM);
    const loops = _marchingSquaresContour(sdfSmooth, gridW, gridH, 0.0);

    let baseOuterPoly = [];
    if (loops.length > 0) {
      let best = loops[0], bestA = Math.abs(_polygonSignedArea(loops[0]));
      for (let i = 1; i < loops.length; i++) {
        const a = Math.abs(_polygonSignedArea(loops[i]));
        if (a > bestA) { bestA = a; best = loops[i]; }
      }
      let mmPts = best.map(([px, py]) => [
        (px / PPM) - totalW * 0.5 - padMm + midX,
        (gridH * 0.5 - py) / PPM + midY,
      ]);
      mmPts = _chaikinSmooth(mmPts, 2);
      mmPts = _rdpSimplify(mmPts, 0.04);
      baseOuterPoly = _cleanPolygonPoints(mmPts);
    }

    const baseHole = [];
    let holeCenter = null;
    if (loopX !== null) {
      holeCenter = [loopX, loopY];
      for (let i = 0; i < 24; i++) {
        const a = 2 * Math.PI * (i / 24);
        baseHole.push([loopX + holeR * Math.cos(a), loopY + holeR * Math.sin(a)]);
      }
    }

    return { baseOuterPoly, baseHole, holeCenter };
  }

  function _polyToThreeShape(outer, holes = []) {
    const s = new THREE.Shape();
    outer.forEach((p, idx) => {
      if (idx === 0) s.moveTo(p[0], p[1]);
      else s.lineTo(p[0], p[1]);
    });
    s.closePath();
    for (const h of holes) {
      if (!h || h.length < 3) continue;
      const hp = new THREE.Path();
      h.forEach((p, idx) => {
        if (idx === 0) hp.moveTo(p[0], p[1]);
        else hp.lineTo(p[0], p[1]);
      });
      hp.closePath();
      s.holes.push(hp);
    }
    return s;
  }

  function _disposeObj(obj) {
    if (!obj) return;
    _scene.remove(obj);
    obj.traverse(child => {
      if (child.geometry) child.geometry.dispose();
      if (child.material) {
        if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
        else child.material.dispose();
      }
    });
  }

  function _makeFilamentMaterial(hex, isMetallicCapable = true) {
    const isGold = isMetallicCapable && (hex.toLowerCase() === '#d4af37' || hex.toLowerCase() === '#ffd700');
    return new THREE.MeshStandardMaterial({
      color: new THREE.Color(hex),
      roughness: isGold ? 0.22 : 0.38,
      metalness: isGold ? 0.48 : 0.08,
    });
  }

  function _setObjColor(obj, hex, isMetallicCapable = true) {
    if (!obj) return;
    const isGold = isMetallicCapable && (hex.toLowerCase() === '#d4af37' || hex.toLowerCase() === '#ffd700');
    obj.traverse(child => {
      if (child.material) {
        child.material.color.set(hex);
        child.material.metalness = isGold ? 0.48 : 0.08;
        child.material.roughness = isGold ? 0.22 : 0.38;
      }
    });
  }

  /* ══════════════════════════════════════════════════════════
     PARAMETRIC 3D MESH GENERATOR (1:1 MATCH WITH PYTHON 3MF)
  ══════════════════════════════════════════════════════════ */
  function _rebuildMesh() {
    if (!_scene) return;

    _disposeObj(_baseMesh);  _baseMesh = null;
    _disposeObj(_textMesh);  _textMesh = null;
    _disposeObj(_charmMesh); _charmMesh = null;
    _disposeObj(_ringMesh);  _ringMesh = null;

    const fontData = FONTS_DATA[state.fontKey] || FONTS_DATA['helvetiker'];
    if (!fontData || !fontData.glyphs) return;

    const glyphs = fontData.glyphs;
    const textRaw = (state.text && state.text.trim()) ? state.text.trim() : 'Your Name';
    const targetLengthMap = { compact: 55.0, standard: 75.0, large: 95.0 };
    const targetWidth = targetLengthMap[state.sizePreset] || 75.0;

    let totalAdvance = 0;
    for (const ch of textRaw) {
      const g = glyphs[ch] || glyphs['?'] || { ha: 600 };
      totalAdvance += (g.ha !== undefined ? g.ha : 600);
    }
    if (totalAdvance <= 0) totalAdvance = 1000;
    const scale = (targetWidth * 0.72) / totalAdvance;

    let allLetterShapes = [];
    let cursorX = 0;
    for (const ch of textRaw) {
      const g = glyphs[ch] || glyphs['?'];
      if (g) {
        const shapes = _parseGlyphContours(g, scale, cursorX, 14);
        allLetterShapes.push(...shapes);
        cursorX += (g.ha !== undefined ? g.ha : 600) * scale;
      }
    }
    if (!allLetterShapes.length) {
      allLetterShapes = [{ outer: [[-15, -6], [15, -6], [15, 6], [-15, 6]], holes: [] }];
    }

    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const s of allLetterShapes) {
      for (const p of s.outer) {
        if (p[0] < minX) minX = p[0];
        if (p[0] > maxX) maxX = p[0];
        if (p[1] < minY) minY = p[1];
        if (p[1] > maxY) maxY = p[1];
      }
    }
    const rawH = Math.max(maxY - minY, 1e-3);
    const maxH = targetWidth * 0.25;
    const hClamp = rawH > maxH ? (maxH / rawH) : 1.0;

    const cx = (minX + maxX) * 0.5;
    const cy = (minY + maxY) * 0.5;
    const textW = (maxX - minX) * hClamp;
    const textH = rawH * hClamp;

    let centeredLetters = allLetterShapes.map(s => ({
      outer: s.outer.map(([x, y]) => [(x - cx) * hClamp, (y - cy) * hClamp]),
      holes: s.holes.map(h => h.map(([x, y]) => [(x - cx) * hClamp, (y - cy) * hClamp])),
    }));

    let charmShapes = [];
    const charmSize = Math.min(Math.max(textH * 0.90, 11.0), 16.0);
    if (state.charm && state.charm !== 'none') {
      const rawCharms = _getCharmPolygons(state.charm, charmSize);
      if (rawCharms.length) {
        const offsetX = textW * 0.5 + charmSize * 0.55 + 2.2;
        charmShapes = rawCharms.map(c => ({
          outer: c.outer.map(([x, y]) => [x + offsetX, y]),
          holes: c.holes.map(h => h.map(([x, y]) => [x + offsetX, y])),
        }));
      }
    }

    let allCombined = centeredLetters.concat(charmShapes);
    let combMinX = Infinity, combMaxX = -Infinity, combMinY = Infinity, combMaxY = -Infinity;
    for (const s of allCombined) {
      for (const p of s.outer) {
        if (p[0] < combMinX) combMinX = p[0];
        if (p[0] > combMaxX) combMaxX = p[0];
        if (p[1] < combMinY) combMinY = p[1];
        if (p[1] > combMaxY) combMaxY = p[1];
      }
    }
    const midX = (combMinX + combMaxX) * 0.5;
    const midY = (combMinY + combMaxY) * 0.5;
    if (Math.abs(midX) > 1e-6 || Math.abs(midY) > 1e-6) {
      centeredLetters = centeredLetters.map(s => ({
        outer: s.outer.map(([x, y]) => [x - midX, y - midY]),
        holes: s.holes.map(h => h.map(([x, y]) => [x - midX, y - midY])),
      }));
      charmShapes = charmShapes.map(s => ({
        outer: s.outer.map(([x, y]) => [x - midX, y - midY]),
        holes: s.holes.map(h => h.map(([x, y]) => [x - midX, y - midY])),
      }));
      allCombined = centeredLetters.concat(charmShapes);
      combMinX -= midX; combMaxX -= midX;
      combMinY -= midY; combMaxY -= midY;
    }

    const totalW = combMaxX - combMinX;
    const totalH = combMaxY - combMinY;

    let baseOuterPoly = [];
    let baseHole = [];
    let holeCenter = null;

    if (state.shape === 'contour') {
      const res = _buildSmoothContourBase(allCombined, state.holePos, combMinX, combMaxX, combMinY, combMaxY);
      baseOuterPoly = res.baseOuterPoly;
      baseHole = res.baseHole;
      holeCenter = res.holeCenter;
    } else {
      const padX = 6.5, padY = 5.5, loopExtra = 11.0;
      const W = Math.max(totalW + padX * 2, 40.0);
      const H = Math.max(totalH + padY * 2, 18.0);
      const x0 = -W * 0.5 - (state.holePos === 'left' ? loopExtra : 0);
      const x1 =  W * 0.5 + (state.holePos === 'right' ? loopExtra : 0);
      const y0 = -H * 0.5;
      const y1 =  H * 0.5 + (state.holePos === 'top' ? loopExtra * 0.85 : 0);
      const radius = Math.min(H * 0.44, 8.5);

      if (state.shape === 'pill') {
        const r = (y1 - y0) * 0.5;
        const segs = 32;
        for (let i = 0; i <= segs; i++) {
          const a = -Math.PI * 0.5 + Math.PI * (i / segs);
          baseOuterPoly.push([x1 - r + r * Math.cos(a), (y0 + y1) * 0.5 + r * Math.sin(a)]);
        }
        for (let i = 0; i <= segs; i++) {
          const a = Math.PI * 0.5 + Math.PI * (i / segs);
          baseOuterPoly.push([x0 + r + r * Math.cos(a), (y0 + y1) * 0.5 + r * Math.sin(a)]);
        }
      } else if (state.shape === 'hex') {
        const ch = Math.min(8.5, H * 0.40);
        const midYVal = (y0 + y1) * 0.5;
        const corners = [[x0 + ch, y0], [x1 - ch, y0], [x1, midYVal], [x1 - ch, y1], [x0 + ch, y1], [x0, midYVal]];
        const filletR = 2.2;
        for (let ci = 0; ci < 6; ci++) {
          const pPrev = corners[(ci + 5) % 6], pCurr = corners[ci], pNext = corners[(ci + 1) % 6];
          const v1 = [pPrev[0] - pCurr[0], pPrev[1] - pCurr[1]];
          const v2 = [pNext[0] - pCurr[0], pNext[1] - pCurr[1]];
          const l1 = Math.max(Math.hypot(v1[0], v1[1]), 1e-6);
          const l2 = Math.max(Math.hypot(v2[0], v2[1]), 1e-6);
          const d = Math.min(filletR, l1 * 0.3, l2 * 0.3);
          const aPt = [pCurr[0] + (v1[0] / l1) * d, pCurr[1] + (v1[1] / l1) * d];
          const bPt = [pCurr[0] + (v2[0] / l2) * d, pCurr[1] + (v2[1] / l2) * d];
          for (let s = 0; s <= 6; s++) {
            const t = s / 6, mt = 1 - t;
            baseOuterPoly.push([
              mt * mt * aPt[0] + 2 * mt * t * pCurr[0] + t * t * bPt[0],
              mt * mt * aPt[1] + 2 * mt * t * pCurr[1] + t * t * bPt[1],
            ]);
          }
        }
      } else { // tag
        const segs = 16;
        for (let i = 0; i <= segs; i++) {
          const a = -Math.PI * 0.5 + (Math.PI * 0.5) * (i / segs);
          baseOuterPoly.push([x1 - radius + radius * Math.cos(a), y0 + radius + radius * Math.sin(a)]);
        }
        for (let i = 0; i <= segs; i++) {
          const a = (Math.PI * 0.5) * (i / segs);
          baseOuterPoly.push([x1 - radius + radius * Math.cos(a), y1 - radius + radius * Math.sin(a)]);
        }
        for (let i = 0; i <= segs; i++) {
          const a = Math.PI * 0.5 + (Math.PI * 0.5) * (i / segs);
          baseOuterPoly.push([x0 + radius + radius * Math.cos(a), y1 - radius + radius * Math.sin(a)]);
        }
        for (let i = 0; i <= segs; i++) {
          const a = Math.PI + (Math.PI * 0.5) * (i / segs);
          baseOuterPoly.push([x0 + radius + radius * Math.cos(a), y0 + radius + radius * Math.sin(a)]);
        }
      }

      if (state.holePos !== 'none') {
        const hx = state.holePos === 'left' ? x0 + 6.4 : (state.holePos === 'right' ? x1 - 6.4 : (x0 + x1) * 0.5);
        const hy = state.holePos !== 'top' ? (y0 + y1) * 0.5 : y1 - 6.4;
        holeCenter = [hx, hy];
        for (let i = 0; i < 24; i++) {
          const a = 2 * Math.PI * (i / 24);
          baseHole.push([hx + 2.2 * Math.cos(a), hy + 2.2 * Math.sin(a)]);
        }
      }
    }

    if (baseOuterPoly.length < 3) {
      baseOuterPoly = [[-totalW * 0.5 - 10, -12], [totalW * 0.5 + 10, -12], [totalW * 0.5 + 10, 12], [-totalW * 0.5 - 10, 12]];
    }

    const baseMat = _makeFilamentMaterial(state.baseColor, false);
    const baseGroup = new THREE.Group();

    if (state.textStyle === 'engraved') {
      const zPocket = Math.max(0.8, state.baseThickness - 1.0);
      const lowerShape = _polyToThreeShape(baseOuterPoly, baseHole.length ? [baseHole] : []);
      const lowerGeo = new THREE.ExtrudeGeometry(lowerShape, { depth: zPocket, bevelEnabled: false, curveSegments: 1 });
      const lowerMesh = new THREE.Mesh(lowerGeo, baseMat);
      lowerMesh.castShadow = true;
      lowerMesh.receiveShadow = true;
      baseGroup.add(lowerMesh);

      const collarHoles = baseHole.length ? [baseHole] : [];
      const islandPolys = [];
      for (const s of allCombined) {
        collarHoles.push(s.outer);
        for (const h of s.holes) islandPolys.push(h);
      }
      const collarShape = _polyToThreeShape(baseOuterPoly, collarHoles);
      const collarGeo = new THREE.ExtrudeGeometry(collarShape, { depth: state.baseThickness - zPocket, bevelEnabled: false, curveSegments: 1 });
      collarGeo.translate(0, 0, zPocket);
      const collarMesh = new THREE.Mesh(collarGeo, baseMat);
      collarMesh.castShadow = true;
      collarMesh.receiveShadow = true;
      baseGroup.add(collarMesh);

      for (const isl of islandPolys) {
        const islShape = _polyToThreeShape(isl, []);
        const islGeo = new THREE.ExtrudeGeometry(islShape, { depth: state.baseThickness - zPocket, bevelEnabled: false, curveSegments: 1 });
        islGeo.translate(0, 0, zPocket);
        const islMesh = new THREE.Mesh(islGeo, baseMat);
        islMesh.castShadow = true;
        islMesh.receiveShadow = true;
        baseGroup.add(islMesh);
      }
    } else {
      const baseShape = _polyToThreeShape(baseOuterPoly, baseHole.length ? [baseHole] : []);
      const baseGeo = new THREE.ExtrudeGeometry(baseShape, { depth: state.baseThickness, bevelEnabled: false, curveSegments: 1 });
      const bMesh = new THREE.Mesh(baseGeo, baseMat);
      bMesh.castShadow = true;
      bMesh.receiveShadow = true;
      baseGroup.add(bMesh);
    }
    _baseMesh = baseGroup;
    _scene.add(_baseMesh);

    let zTextMin, zTextMax;
    if (state.textStyle === 'flush') {
      zTextMin = Math.max(0, state.baseThickness - 1.6);
      zTextMax = state.baseThickness + 0.02;
    } else if (state.textStyle === 'engraved') {
      const zPocket = Math.max(0.8, state.baseThickness - 1.0);
      zTextMin = Math.max(0, zPocket - 0.6);
      zTextMax = zPocket + 0.02;
    } else {
      zTextMin = Math.max(0, state.baseThickness - 1.6);
      zTextMax = state.baseThickness + state.textHeight;
    }
    const extrudeDepth = Math.max(0.2, zTextMax - zTextMin);

    const textMat = _makeFilamentMaterial(state.textColor, true);
    const textGroup = new THREE.Group();
    const textShapes = centeredLetters.map(s => _polyToThreeShape(s.outer, s.holes));
    if (textShapes.length) {
      const tGeo = new THREE.ExtrudeGeometry(textShapes, { depth: extrudeDepth, bevelEnabled: false, curveSegments: 1 });
      tGeo.translate(0, 0, zTextMin);
      const tMesh = new THREE.Mesh(tGeo, textMat);
      tMesh.castShadow = true;
      textGroup.add(tMesh);
    }
    _textMesh = textGroup;
    _scene.add(_textMesh);

    if (charmShapes.length) {
      const charmMat = _makeFilamentMaterial(state.charmColor, true);
      const charmGroup = new THREE.Group();
      const cShapes = charmShapes.map(s => _polyToThreeShape(s.outer, s.holes));
      const cGeo = new THREE.ExtrudeGeometry(cShapes, { depth: extrudeDepth, bevelEnabled: false, curveSegments: 1 });
      cGeo.translate(0, 0, zTextMin);
      const cMesh = new THREE.Mesh(cGeo, charmMat);
      cMesh.castShadow = true;
      charmGroup.add(cMesh);
      _charmMesh = charmGroup;
      _scene.add(_charmMesh);
    }

    if (holeCenter && state.holePos !== 'none') {
      _ringMesh = _generateKeyringMesh(holeCenter, state.holePos);
      if (_ringMesh) _scene.add(_ringMesh);
    }

    _updateDimensionBadge(baseOuterPoly, zTextMax);
  }

  /* ── 3D Chrome Split Ring ── */
  function _generateKeyringMesh(holeCenter, holePos) {
    if (!holeCenter || holePos === 'none') return null;
    const [hx, hy] = holeCenter;
    const ringGeo = new THREE.TorusGeometry(6.8, 0.95, 16, 40);
    const ringMat = new THREE.MeshStandardMaterial({
      color: 0xe0e0e0,
      metalness: 0.95,
      roughness: 0.15,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    if (holePos === 'left') {
      ring.position.set(hx - 5.6, hy, state.baseThickness * 0.5);
      ring.rotation.set(0.28, 0.35, 0);
    } else if (holePos === 'right') {
      ring.position.set(hx + 5.6, hy, state.baseThickness * 0.5);
      ring.rotation.set(0.28, -0.35, 0);
    } else if (holePos === 'top') {
      ring.position.set(hx, hy + 5.6, state.baseThickness * 0.5);
      ring.rotation.set(-0.35, 0.25, 0);
    }
    return ring;
  }

  function _updateDimensionBadge(baseOuterPoly, zTextMax) {
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const p of baseOuterPoly) {
      if (p[0] < minX) minX = p[0];
      if (p[0] > maxX) maxX = p[0];
      if (p[1] < minY) minY = p[1];
      if (p[1] > maxY) maxY = p[1];
    }
    const w = (maxX - minX).toFixed(1);
    const h = (maxY - minY).toFixed(1);
    const z = Math.max(zTextMax, state.baseThickness).toFixed(1);

    const el = document.getElementById('kcDimBadge');
    if (el) el.textContent = `${w} mm × ${h} mm × ${z} mm`;
  }

  /* ══════════════════════════════════════════════════════════
     WHATSAPP ORDER DISPATCHER (Clean, Compact & Easy)
  ══════════════════════════════════════════════════════════ */
  function orderViaWhatsApp() {
    const customerName = (state.text && state.text.trim()) ? state.text.trim() : 'Your Name';

    // Compact Reference Code for python desktop decoder
    const designCode = `KC|${customerName}|${state.fontKey}|${state.shape}|${state.textStyle}|${state.baseColor}|${state.textColor}|${state.charm}|${state.charmColor}|${state.holePos}|${state.sizePreset}`;

    const msg = [
      `Hi, I want to order from your website:`,
      ``,
      `Product: Custom 3D Keychain (${customerName})`,
      `Quantity: 1`,
      `Keychain Code: \`${designCode}\``,
      ``,
      `Share total price and delivery details.`
    ].join('\n');

    const whatsappNumber = (typeof Config !== 'undefined' && Config.WHATSAPP) ? Config.WHATSAPP : '918433595240';
    const url = `https://wa.me/${whatsappNumber}?text=${encodeURIComponent(msg)}`;
    window.open(url, '_blank', 'noopener,noreferrer');
    if (typeof Utils !== 'undefined' && Utils.toast) {
      Utils.toast('Opening WhatsApp with your order! 🚀');
    }
  }

  /* ══════════════════════════════════════════════════════════
     UI BINDINGS & CONTROLS
  ══════════════════════════════════════════════════════════ */
  function _bindUI() {
    // Text input (preserves both uppercase and lowercase)
    const textInput = document.getElementById('kcTextInput');
    if (textInput) {
      textInput.value = state.text;
    }
    textInput?.addEventListener('input', e => {
      state.text = e.target.value;
      _rebuildMesh();
    });

    // Font selection
    document.querySelectorAll('.kc-font-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        document.querySelectorAll('.kc-font-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.fontKey = btn.dataset.font;
        await _loadFont(state.fontKey);
        _rebuildMesh();
      });
    });

    // Text Print Style selection (Raised, Flush Infill, Engraved)
    document.querySelectorAll('.kc-style-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.kc-style-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.textStyle = btn.dataset.style;
        _rebuildMesh();
      });
    });

    // Shape selection
    document.querySelectorAll('.kc-shape-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.kc-shape-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.shape = btn.dataset.shape;
        _rebuildMesh();
      });
    });

    // Charm selection
    document.querySelectorAll('.kc-charm-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.kc-charm-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.charm = btn.dataset.charm;
        _rebuildMesh();
      });
    });

    // Base color swatches
    document.querySelectorAll('#kcBaseSwatches .kc-swatch').forEach(sw => {
      sw.addEventListener('click', () => {
        document.querySelectorAll('#kcBaseSwatches .kc-swatch').forEach(s => s.classList.remove('active'));
        sw.classList.add('active');
        state.baseColor = sw.dataset.color;
        _setObjColor(_baseMesh, state.baseColor, false);
      });
    });

    // Text color swatches
    document.querySelectorAll('#kcTextSwatches .kc-swatch').forEach(sw => {
      sw.addEventListener('click', () => {
        document.querySelectorAll('#kcTextSwatches .kc-swatch').forEach(s => s.classList.remove('active'));
        sw.classList.add('active');
        state.textColor = sw.dataset.color;
        _setObjColor(_textMesh, state.textColor, true);
      });
    });

    // Charm color swatches
    document.querySelectorAll('#kcCharmSwatches .kc-swatch').forEach(sw => {
      sw.addEventListener('click', () => {
        document.querySelectorAll('#kcCharmSwatches .kc-swatch').forEach(s => s.classList.remove('active'));
        sw.classList.add('active');
        state.charmColor = sw.dataset.color;
        _setObjColor(_charmMesh, state.charmColor, true);
      });
    });

    // Swap Colors button
    document.getElementById('kcSwapColors')?.addEventListener('click', () => {
      const temp = state.baseColor;
      state.baseColor = state.textColor;
      state.textColor = temp;
      _setObjColor(_baseMesh, state.baseColor, false);
      _setObjColor(_textMesh, state.textColor, true);
      _highlightActiveSwatches();
    });

    // Hole position
    document.querySelectorAll('.kc-hole-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.kc-hole-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.holePos = btn.dataset.pos;
        _rebuildMesh();
      });
    });

    // Size preset
    document.querySelectorAll('.kc-size-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.kc-size-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.sizePreset = btn.dataset.size;
        _rebuildMesh();
      });
    });

    // Camera view presets
    document.getElementById('kcView3D')?.addEventListener('click', () => {
      document.getElementById('kcView3D')?.classList.add('active');
      document.getElementById('kcViewTop')?.classList.remove('active');
      _targetRot = { x: 0.32, y: -0.22 };
      _targetZoom = 85;
    });
    document.getElementById('kcViewTop')?.addEventListener('click', () => {
      document.getElementById('kcViewTop')?.classList.add('active');
      document.getElementById('kcView3D')?.classList.remove('active');
      _targetRot = { x: 0, y: 0 };
      _targetZoom = 75;
    });

    // WhatsApp Order Action button
    document.getElementById('kcOrderWhatsApp')?.addEventListener('click', orderViaWhatsApp);

    // Tab switcher inside mobile controls
    document.querySelectorAll('.kc-subtab').forEach(tab => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('.kc-subtab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.kc-tab-panel').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        const panelId = tab.dataset.panel;
        const panel = document.getElementById(panelId);
        if (panel) panel.classList.add('active');
      });
    });
  }

  function _highlightActiveSwatches() {
    document.querySelectorAll('#kcBaseSwatches .kc-swatch').forEach(s => {
      s.classList.toggle('active', s.dataset.color.toLowerCase() === state.baseColor.toLowerCase());
    });
    document.querySelectorAll('#kcTextSwatches .kc-swatch').forEach(s => {
      s.classList.toggle('active', s.dataset.color.toLowerCase() === state.textColor.toLowerCase());
    });
    document.querySelectorAll('#kcCharmSwatches .kc-swatch').forEach(s => {
      s.classList.toggle('active', s.dataset.color.toLowerCase() === state.charmColor.toLowerCase());
    });
  }

  /* ══════════════════════════════════════════════════════════
     ALIVE BUTTONS & GOLDEN SPARK BORDER ANIMATION
     Triggers when visitor views Keychain Studio for the first time.
     Creates a snake light wave followed by alive breathing golden sparks.
  ══════════════════════════════════════════════════════════ */
  let _hasTriggeredGlow = false;

  function triggerButtonGlow() {
    const tabs = Array.from(document.querySelectorAll('.kc-subtabs .kc-subtab'));
    const input = document.getElementById('kcTextInput');
    if (!tabs.length && !input) return;

    // 1. Golden spark line actively tracing the text input
    if (input) {
      input.classList.add('kc-input-alive');
    }

    // 2. Snake light traveling across the 5 buttons
    const snakeDelay = 160; // ms per tab
    const rounds = 2;       // 2 swift snake sweeps across the 5 buttons
    let step = 0;
    const totalSteps = tabs.length * rounds;

    const snakeInterval = setInterval(() => {
      const activeIdx = step % tabs.length;
      tabs.forEach((t, i) => {
        if (i === activeIdx) {
          t.classList.add('kc-tab-snake-active');
        } else {
          t.classList.remove('kc-tab-snake-active');
        }
      });
      step++;

      if (step >= totalSteps) {
        clearInterval(snakeInterval);
        // Clear snake class from all buttons
        tabs.forEach(t => t.classList.remove('kc-tab-snake-active'));

        // Put all buttons in "alive" golden spark state so they feel alive for sometime
        tabs.forEach(t => t.classList.add('kc-spark-alive'));

        // Let them feel alive for ~4.5 seconds, then gracefully fade out
        setTimeout(() => {
          stopAliveAnimation();
        }, 4500);
      }
    }, snakeDelay);

    function stopAliveAnimation() {
      clearInterval(snakeInterval);
      tabs.forEach(t => {
        t.classList.remove('kc-tab-snake-active');
        t.classList.remove('kc-spark-alive');
      });
      if (input) input.classList.remove('kc-input-alive');
    }

    // If user clicks any button or interacts with input, immediately transition to normal
    tabs.forEach(t => t.addEventListener('click', stopAliveAnimation, { once: true }));
    if (input) {
      input.addEventListener('focus', stopAliveAnimation, { once: true });
      input.addEventListener('input', stopAliveAnimation, { once: true });
    }
  }

  function _setupFirstTimeGlow() {
    const sec = document.getElementById('keychainStudioSection');
    if (!sec) return;

    const runOnce = () => {
      if (_hasTriggeredGlow) return;
      _hasTriggeredGlow = true;
      setTimeout(triggerButtonGlow, 350);
    };

    // If section is visible right now in viewport, run
    if (!sec.classList.contains('hidden')) {
      const rect = sec.getBoundingClientRect();
      if (rect.top < window.innerHeight && rect.bottom > 0) {
        runOnce();
        return;
      }
    }

    // When splash screen finishes
    window.addEventListener('pniktrix:splash_done', () => {
      if (!sec.classList.contains('hidden')) {
        runOnce();
      }
    }, { once: true });

    // IntersectionObserver when user scrolls to it
    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
          if (entry.isIntersecting && !_hasTriggeredGlow && !sec.classList.contains('hidden')) {
            observer.disconnect();
            runOnce();
          }
        });
      }, { threshold: 0.15 });
      observer.observe(sec);
    }
  }

  function show() {
    const sec = document.getElementById('keychainStudioSection');
    if (!sec) return;
    sec.classList.remove('hidden');
    sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
    setTimeout(() => {
      if (!_isInitialized) {
        init('keychainStudioSection');
      } else {
        _onResize();
        if (!_baseMesh) _rebuildMesh();
      }
      if (!_hasTriggeredGlow) {
        _hasTriggeredGlow = true;
        setTimeout(triggerButtonGlow, 350);
      }
    }, 100);
  }

  function hide() {
    const sec = document.getElementById('keychainStudioSection');
    sec?.classList.add('hidden');
  }

  return { init, show, hide, triggerButtonGlow, orderViaWhatsApp, getState: () => ({ ...state }) };
})();

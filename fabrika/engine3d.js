// Fabrika gerçek 3D katmanı (three.js, WebGL). engine.html'deki "s3d" sahnelerini çizer.
// Her şey sahne zamanı u'nun fonksiyonu (saat yok) -> kare kare deterministik render.
import * as THREE from 'three';
import { EffectComposer } from './vendor/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from './vendor/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './vendor/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from './vendor/jsm/postprocessing/OutputPass.js';
import { ShaderPass } from './vendor/jsm/postprocessing/ShaderPass.js';
import { RGBELoader } from './vendor/jsm/loaders/RGBELoader.js';
import { GLTFLoader } from './vendor/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from './vendor/jsm/utils/SkeletonUtils.js';

const W = 1080, H = 1920, D2R = Math.PI / 180, RS = .72;   // RS: iç render ölçeği (yazılımsal WebGL hızı için), 2D katmanda 1080x1920'ye büyütülür
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = x => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 };
const seg = (t, a, b) => clamp((t - a) / Math.max(1e-6, b - a));
let renderer, composer, bloom, rpass, grade, canvas, PAL = {}, TH = {}, KG = {};   // KG: fabrika/standartlar.py GORSEL (spec.kalite.gorsel)
const GRADE = {   // renk/kontrast derecelendirme + vinyet (OutputPass'ten sonra, görüntü uzayında)
  uniforms: { tDiffuse: { value: null }, contrast: { value: 1 }, saturation: { value: 1 }, vignette: { value: 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: 'uniform sampler2D tDiffuse; uniform float contrast, saturation, vignette; varying vec2 vUv;' +
    'void main(){ vec4 c = texture2D(tDiffuse, vUv); float l = dot(c.rgb, vec3(.2126,.7152,.0722)); vec3 g = mix(vec3(l), c.rgb, saturation);' +
    'g = (g - .5) * contrast + .5; float d = distance(vUv, vec2(.5)); g *= 1.0 - vignette * smoothstep(.35, .85, d); gl_FragColor = vec4(clamp(g, 0., 1.), c.a); }'
};
const A = {};   // gerçek dokular (NASA Dünya/Ay haritaları) ve HDRI ışık ortamları (Poly Haven, CC0)

// ---------- gürültü (tohumlu 3D değer gürültüsü, küre üstünde dikişsiz doku için)
function hash(x, y, z, s) { let h = (x * 374761393 + y * 668265263 + z * 2147483647 + s * 1442695041) | 0; h = (h ^ (h >>> 13)) * 1274126177 | 0; return ((h ^ (h >>> 16)) >>> 0) / 4294967296 }
function vnoise(x, y, z, s) {
  const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z), xf = x - xi, yf = y - yi, zf = z - zi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf), w = zf * zf * (3 - 2 * zf); let r = 0;
  for (let dz = 0; dz < 2; dz++) for (let dy = 0; dy < 2; dy++) for (let dx = 0; dx < 2; dx++)
    r += hash(xi + dx, yi + dy, zi + dz, s) * (dx ? u : 1 - u) * (dy ? v : 1 - v) * (dz ? w : 1 - w);
  return r;
}
function fbm(x, y, z, s, oct = 5) { let a = .5, f = 1, r = 0; for (let i = 0; i < oct; i++) { r += a * vnoise(x * f, y * f, z * f, s + i * 17); a *= .5; f *= 2.03 } return r / (1 - Math.pow(.5, oct)) }
const mix = (a, b, f) => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
const hex = h => { h = h.replace('#', ''); return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)] };

// Eşdikdörtgen doku: fn(x,y,z,lat) -> [r,g,b,a] (0-255). Bump için gri ton da döner.
function sphereTex(fn, w = 1024, h = 512) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'), im = g.createImageData(w, h);
  const b = document.createElement('canvas'); b.width = w; b.height = h; const bg = b.getContext('2d'), bim = bg.createImageData(w, h);
  for (let j = 0; j < h; j++) { const lat = (j / h - .5) * Math.PI, cl = Math.cos(lat), y = Math.sin(lat);
    for (let i = 0; i < w; i++) { const lon = i / w * 2 * Math.PI, x = cl * Math.cos(lon), z = cl * Math.sin(lon);
      const [r, gg, bb, a = 255, bump = 128] = fn(x, -y, z, -lat), k = (j * w + i) * 4;
      im.data[k] = r; im.data[k + 1] = gg; im.data[k + 2] = bb; im.data[k + 3] = a; bim.data[k] = bim.data[k + 1] = bim.data[k + 2] = bump; bim.data[k + 3] = 255 } }
  g.putImageData(im, 0, 0); bg.putImageData(bim, 0, 0);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  const bt = new THREE.CanvasTexture(b); return [t, bt];
}

const PRESETS = {
  earth: (x, y, z, lat, s) => { const n = fbm(x * 2.2, y * 2.2, z * 2.2, s), d = fbm(x * 8, y * 8, z * 8, s + 3, 3);
    if (Math.abs(lat) > 1.25 + .1 * d) return [235, 242, 250, 255, 200];
    if (n < .52) { const f = clamp((n - .3) / .22); return [...mix([8, 28, 74], [22, 92, 150], f), 255, 60] }
    const f = clamp((n - .52) / .2), base = Math.abs(lat) < .45 ? mix([70, 112, 46], [160, 140, 90], d) : mix([60, 98, 52], [110, 110, 80], d);
    return [...mix(base, [150, 130, 105], f * .7), 255, 120 + 120 * f] },
  clouds: (x, y, z, lat, s) => { const n = fbm(x * 3, y * 5, z * 3, s + 9); const a = clamp((n - .5) * 3.2) * 235; return [255, 255, 255, a, 128] },
  mars: (x, y, z, lat, s) => { const n = fbm(x * 2.5, y * 2.5, z * 2.5, s), d = fbm(x * 9, y * 9, z * 9, s + 5, 3);
    if (Math.abs(lat) > 1.38) return [240, 230, 225, 255, 190]; return [...mix(mix([120, 45, 22], [205, 95, 50], n), [90, 50, 40], clamp((.45 - n) * 2) * d), 255, 90 + 140 * n] },
  venus: (x, y, z, lat, s) => { const n = fbm(x * 1.5 + y * 3, y * 6, z * 1.5, s); return [...mix([170, 120, 60], [240, 210, 150], n), 255, 128] },
  jupiter: (x, y, z, lat, s) => { const t = fbm(x * 2, y * 2, z * 2, s, 4), b = Math.sin((y + .12 * t) * 22); let c = mix([150, 105, 70], [235, 215, 185], .5 + .5 * b);
    const spot = Math.hypot(x - .62, (y + .35) * 1.6, z - .62); if (spot < .2) c = mix([185, 80, 50], c, spot / .2); return [...c, 255, 128] },
  saturn: (x, y, z, lat, s) => { const t = fbm(x * 2, y * 2, z * 2, s, 3), b = Math.sin((y + .05 * t) * 18); return [...mix([180, 150, 100], [235, 215, 165], .5 + .5 * b), 255, 128] },
  neptune: (x, y, z, lat, s) => { const t = fbm(x * 2, y * 4, z * 2, s, 4); return [...mix([30, 70, 180], [90, 150, 230], t), 255, 128] },
  ice: (x, y, z, lat, s) => { const t = fbm(x * 3, y * 3, z * 3, s); return [...mix([170, 200, 225], [245, 250, 255], t), 255, 100 + 100 * t] },
  moon: (x, y, z, lat, s) => { let n = fbm(x * 3, y * 3, z * 3, s), c = 0;
    for (let k = 0; k < 40; k++) { const cx = hash(k, 1, 2, s) * 2 - 1, cy = hash(k, 3, 4, s) * 2 - 1, cz = hash(k, 5, 6, s) * 2 - 1, L = Math.hypot(cx, cy, cz) || 1, r = .04 + .12 * hash(k, 7, 8, s);
      const d = Math.hypot(x - cx / L, y - cy / L, z - cz / L) / r; if (d < 1) c += (d > .8 ? .5 : -.35) * (1 - d * .3) }
    const v = clamp(.35 + .45 * n + .2 * c); return [...mix([70, 70, 74], [200, 200, 205], v), 255, 128 + 110 * c] },
  rock: (x, y, z, lat, s) => { const n = fbm(x * 4, y * 4, z * 4, s); return [...mix([80, 70, 62], [170, 155, 140], n), 255, 255 * n] },
  sun: (x, y, z, lat, s) => { const g = fbm(x * 22, y * 22, z * 22, s, 3), b = fbm(x * 3.5, y * 3.5, z * 3.5, s + 9, 4), n = Math.min(1, Math.max(0, .15 + .55 * g + .5 * (b - .45) * 2)), spot = b < .3 ? .55 : 1;   // granülasyon (ince hücreler) + büyük parlak/koyu bölgeler + lekeler
    return [...mix([150, 38, 4], [255, 226, 120], Math.pow(n, 1.25)).map(v => v * spot), 255, 128] },
  lava: (x, y, z, lat, s) => { const n = fbm(x * 4, y * 4, z * 4, s), crack = Math.abs(n - .5) < .04; return crack ? [255, 120, 30, 255, 40] : [...mix([30, 24, 22], [70, 55, 48], n), 255, 200 * n] },
};
const texCache = {};
function presetTex(p, seed) { const k = p + seed; if (!texCache[k]) texCache[k] = sphereTex((x, y, z, lat) => PRESETS[p](x, y, z, lat, seed)); return texCache[k] }

function color(c, fb = '#9fb4c8') { return new THREE.Color(PAL[c] || (typeof c === 'string' && c[0] === '#' ? c : fb)) }

function atmosphere(r, col) {   // kenarda parlayan ince atmosfer kabuğu (fresnel)
  const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.BackSide, blending: THREE.AdditiveBlending,
    uniforms: { c: { value: new THREE.Color(col) } },
    vertexShader: 'varying vec3 n; varying vec3 v; void main(){ n=normalize(normalMatrix*normal); vec4 mv=modelViewMatrix*vec4(position,1.); v=normalize(-mv.xyz); gl_Position=projectionMatrix*mv; }',
    fragmentShader: 'uniform vec3 c; varying vec3 n; varying vec3 v; void main(){ float f=pow(1.0-abs(dot(n,v)),4.0); gl_FragColor=vec4(c,f*.9); }' });
  return new THREE.Mesh(new THREE.SphereGeometry(r * 1.035, 64, 32), m);
}

function corona(r) {   // Güneş tacı: gövdenin çevresinde yumuşak, ışınlı parıltı (additive sprite; koyu kenar çizgisi yok)
  const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); let sd = 41; const R = () => (sd = (sd * 1664525 + 1013904223) % 4294967296) / 4294967296;
  const gr = g.createRadialGradient(256, 256, 96, 256, 256, 256); gr.addColorStop(0, 'rgba(255,214,130,1)'); gr.addColorStop(.12, 'rgba(255,170,70,.75)'); gr.addColorStop(.4, 'rgba(255,110,30,.22)'); gr.addColorStop(1, 'rgba(255,80,10,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 512, 512); g.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 70; i++) { const a = R() * 6.283, l = 130 + R() * 120, w = .02 + R() * .05; g.fillStyle = `rgba(255,${150 + R() * 70 | 0},60,${.05 + R() * .08})`; g.beginPath(); g.moveTo(256 + Math.cos(a - w) * 98, 256 + Math.sin(a - w) * 98); g.lineTo(256 + Math.cos(a) * l, 256 + Math.sin(a) * l); g.lineTo(256 + Math.cos(a + w) * 98, 256 + Math.sin(a + w) * 98); g.fill() }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true })); sp.scale.setScalar(r * 2 * 256 / 100); sp.userData.corona = true; return sp;
}
function ringMesh(r) {
  const c = document.createElement('canvas'); c.width = 512; c.height = 8; const g = c.getContext('2d');
  for (let i = 0; i < 512; i++) { const f = i / 512, a = (.45 + .55 * fbm(f * 14, 0, 0, 77, 3)) * (f < .05 || f > .97 ? 0 : 1) * (Math.abs(f - .62) < .02 ? .1 : 1);
    const k = .82 + .18 * Math.sin(f * 9); g.fillStyle = `rgba(${226 * k | 0},${205 * k | 0},${168 * k | 0},${a})`; g.fillRect(i, 0, 1, 8) }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  const geo = new THREE.RingGeometry(r * 1.3, r * 2.3, 128, 1), pos = geo.attributes.position, uv = geo.attributes.uv, v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) { v.fromBufferAttribute(pos, i); uv.setXY(i, (v.length() - r * 1.3) / (r * 1.0), .5) }
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: t, transparent: true, side: THREE.DoubleSide, roughness: .9, depthWrite: false }));
  m.rotation.x = -Math.PI / 2 + .35; return m;
}

function points(kind, n, seed) {
  const g = new THREE.BufferGeometry(), p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const a = hash(i, 1, 0, seed), b = hash(i, 2, 0, seed), c = hash(i, 3, 0, seed);
    if (kind === 'stars') { const th = a * 6.2832, ph = Math.acos(2 * b - 1), R = 300 + 200 * c; p.set([R * Math.sin(ph) * Math.cos(th), R * Math.cos(ph), R * Math.sin(ph) * Math.sin(th)], i * 3) }
    else p.set([(a - .5) * 30, (b - .5) * 30, (c - .5) * 30], i * 3) }
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  const sz = { stars: 1.6, bubbles: .12, dust: .06, snow: .08 }[kind] || .1;
  const col = { stars: '#ffffff', bubbles: '#bfefff', dust: '#ffe7c2', snow: '#ffffff' }[kind] || '#fff';
  const pts = new THREE.Points(g, new THREE.PointsMaterial({ size: sz, color: col, sizeAttenuation: kind !== 'stars', transparent: true, opacity: kind === 'stars' ? .9 : .7, depthWrite: false }));
  pts.userData.kind = kind; return pts;
}

function skyDome(top, bottom) {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: { a: { value: new THREE.Color(top) }, b: { value: new THREE.Color(bottom) } },
    vertexShader: 'varying float h; void main(){ h=normalize(position).y; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    fragmentShader: 'uniform vec3 a; uniform vec3 b; varying float h; void main(){ gl_FragColor=vec4(mix(b,a,smoothstep(-.2,.6,h)),1.); }' });
  return new THREE.Mesh(new THREE.SphereGeometry(500, 32, 16), m);
}

function environment(scene, env, seed) {
  const L = {};
  if (TH.mat === 'wire') {   // hologram sahnesi: koyu zemin, dönen projektör halkaları, ışık yok (çizgiler kendi parlıyor)
    scene.background = new THREE.Color(PAL.bg || '#03100D');
    const grid = new THREE.PolarGridHelper(8, 16, 6, 64, PAL.cyan || '#38F2C2', PAL.cyan || '#38F2C2'); grid.position.y = -2.2; grid.material.transparent = true; grid.material.opacity = .25; scene.add(grid);
    scene.add(new THREE.AmbientLight('#ffffff', 1)); if (env === 'space') scene.add(points('stars', 900, seed)); return L;
  }
  if (env === 'space') {
    scene.background = new THREE.Color('#02030a'); scene.add(points('stars', 2500, seed));
    L.sun = new THREE.DirectionalLight('#fff4e0', 3.2); L.sun.position.set(-8, 3, 6); scene.add(L.sun, new THREE.AmbientLight('#4060a0', .12));
    if (TH.cold) { scene.background = new THREE.Color('#000'); L.sun.color.set('#cfe6ff'); const rim = new THREE.DirectionalLight('#7fb8ff', 2.5); rim.position.set(6, 2, -8); scene.add(rim) }
    else if (KG.kenar_isigi) { const rim = new THREE.DirectionalLight('#6aa8ff', 1.1); rim.position.set(7, 2.5, -8); scene.add(rim) }   // arkadan kenar ışığı: nesne arka plandan ayrılır (derinlik)
  } else if (env === 'ocean') {
    scene.background = new THREE.Color('#03243a'); scene.fog = new THREE.FogExp2('#06395a', .06);
    L.sun = new THREE.DirectionalLight('#bfe8ff', 2.2); L.sun.position.set(2, 10, 3);
    if (KG.golge) { L.sun.castShadow = true; L.sun.shadow.mapSize.set(KG.golge_harita || 1024, KG.golge_harita || 1024); Object.assign(L.sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, far: 40 }); L.sun.shadow.bias = -.0005 }
    scene.add(L.sun, new THREE.HemisphereLight('#3fa7d6', '#02121e', 1.1));
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80, 120, 120), new THREE.MeshStandardMaterial({ color: '#8a7d5f', roughness: 1 }));
    const pos = floor.geometry.attributes.position; for (let i = 0; i < pos.count; i++) pos.setZ(i, (fbm(pos.getX(i) * .15, pos.getY(i) * .15, 0, seed, 4) - .5) * 2.4);
    floor.geometry.computeVertexNormals(); floor.rotation.x = -Math.PI / 2; floor.position.y = -4; floor.receiveShadow = true; scene.add(floor);
    const b = points('bubbles', 500, seed); scene.add(b);
    for (let k = 0; k < 6; k++) { const ray = new THREE.Mesh(new THREE.PlaneGeometry(1.2 + hash(k, 0, 0, seed) * 2, 30), new THREE.MeshBasicMaterial({ color: '#9fe3ff', transparent: true, opacity: .05, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
      ray.position.set((hash(k, 1, 0, seed) - .5) * 16, 6, -4 - hash(k, 2, 0, seed) * 6); ray.rotation.z = .25; ray.userData.ray = k; scene.add(ray) }
  } else if (env === 'sky') {
    scene.add(skyDome('#3a7bd5', '#e9d8b4')); scene.fog = new THREE.Fog('#d8d2c0', 30, 140);
    if (A.envSky) { scene.environment = A.envSky; scene.environmentIntensity = .7 }
    L.sun = new THREE.DirectionalLight('#fff1d6', 3); L.sun.position.set(-10, 14, 8); L.sun.castShadow = true; L.sun.shadow.mapSize.set(KG.golge_harita || 1024, KG.golge_harita || 1024);
    Object.assign(L.sun.shadow.camera, { left: -30, right: 30, top: 30, bottom: -30, far: 120 }); scene.add(L.sun, new THREE.HemisphereLight('#bcd7ff', '#6b5a3e', 1.2));
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400, 160, 160), new THREE.MeshStandardMaterial({ color: '#c2a878', roughness: 1 }));
    const pos = ground.geometry.attributes.position; for (let i = 0; i < pos.count; i++) pos.setZ(i, (fbm(pos.getX(i) * .03, pos.getY(i) * .03, 0, seed, 4) - .5) * 6 * clamp(Math.hypot(pos.getX(i), pos.getY(i)) / 40));
    ground.geometry.computeVertexNormals(); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  } else {   // studio: koyu stüdyo, yumuşak gölgeli zemin (tarih/teknoloji nesneleri)
    scene.background = new THREE.Color('#0b0f16'); scene.fog = new THREE.Fog('#0b0f16', 20, 60);
    if (A.envStudio) { scene.environment = A.envStudio; scene.environmentIntensity = .55 }
    L.sun = new THREE.SpotLight('#ffffff', 600, 0, .5, .6); L.sun.position.set(6, 14, 8); L.sun.castShadow = true; L.sun.shadow.mapSize.set(KG.golge_harita || 1024, KG.golge_harita || 1024);
    const rim = new THREE.DirectionalLight('#7fc8ff', 1.4); rim.position.set(-8, 4, -6); scene.add(L.sun, rim, new THREE.HemisphereLight('#9fb4c8', '#101418', .5));
    const floor = new THREE.Mesh(new THREE.CircleGeometry(40, 64), new THREE.MeshStandardMaterial({ color: '#1a2230', roughness: .55, metalness: .2 }));
    floor.rotation.x = -Math.PI / 2; floor.position.y = -2; floor.receiveShadow = true; scene.add(floor);
  }
  return L;
}

function makeObject(o, i, seed) {
  const k = o.k, r = o.r || 1; let m;
  const mat = () => new THREE.MeshStandardMaterial({ color: color(o.c || 'muted'), metalness: o.metal ?? .1, roughness: o.rough ?? .5,
    emissive: o.glow ? color(o.c || 'amber') : new THREE.Color(0), emissiveIntensity: o.glow ? 1.2 : 0 });
  if (k === 'planet') {
    const p = PRESETS[o.preset] ? o.preset : 'rock', real = (p === 'earth' && A.earth) || (p === 'moon' && A.moon);
    const [map, bump] = real ? [null, null] : presetTex(p, seed + i * 7);
    const sun = p === 'sun', lava = p === 'lava';
    const mm = p === 'earth' && A.earth ? new THREE.MeshPhongMaterial({ map: A.earth, normalMap: A.earthN, normalScale: new THREE.Vector2(.85, .85), specularMap: A.earthS, specular: new THREE.Color('#3a4a5a'), shininess: 22 })
      : p === 'moon' && A.moon ? new THREE.MeshStandardMaterial({ map: A.moon, bumpMap: A.moon, bumpScale: 3, roughness: 1, metalness: 0 })
      : sun ? new THREE.MeshBasicMaterial({ map, color: new THREE.Color(1.3, 1.0, 0.62) })
      : new THREE.MeshStandardMaterial({ map, bumpMap: bump, bumpScale: p === 'moon' || p === 'rock' || p === 'mars' ? 2.5 : .6, roughness: p === 'earth' ? .75 : .95, metalness: 0,
        emissive: lava ? new THREE.Color('#ff5a1a') : new THREE.Color(0), emissiveMap: lava ? map : null, emissiveIntensity: lava ? .9 : 0 });
    m = new THREE.Group(); const body = new THREE.Mesh(new THREE.SphereGeometry(r, 128, 64), mm); body.castShadow = body.receiveShadow = !sun; m.add(body); m.userData.body = body;
    if (p === 'earth') { const cl = new THREE.Mesh(new THREE.SphereGeometry(r * 1.015, 96, 48), new THREE.MeshStandardMaterial({ map: A.clouds || presetTex('clouds', seed)[0], transparent: true, opacity: A.clouds ? .9 : 1, depthWrite: false, roughness: 1 })); m.add(cl); m.userData.clouds = cl; m.add(atmosphere(r, '#5fb2ff')) }
    else if (p === 'venus') m.add(atmosphere(r, '#ffd28a'));
    else if (p === 'neptune') m.add(atmosphere(r, '#6fb0ff'));
    else if (p === 'mars') m.add(atmosphere(r * .99, '#ff9a6a'));
    else if (sun) { m.add(corona(r)); const pl = new THREE.PointLight('#fff1d0', 40 * r * r, 0, 2); m.add(pl) }
    if (o.ring || p === 'saturn' && o.ring !== false) { const rm = ringMesh(r); m.userData.ringMesh = rm; m.add(rm) }
    body.rotation.z = (o.tilt || (p === 'earth' ? 23.4 : 0)) * D2R;
  } else if (k === 'sphere') { m = new THREE.Mesh(new THREE.SphereGeometry(r, 64, 32), mat()) }
  else if (k === 'box') { const s = o.size || [1, 1, 1]; m = new THREE.Mesh(new THREE.BoxGeometry(...s), mat()) }
  else if (k === 'cylinder') { m = new THREE.Mesh(new THREE.CylinderGeometry(o.r2 ?? r, r, o.h || 2, 64), mat()) }
  else if (k === 'cone') { m = new THREE.Mesh(new THREE.ConeGeometry(r, o.h || 2, 64), mat()) }
  else if (k === 'pyramid') { const g = new THREE.ConeGeometry(r, o.h || r * 1.3, 4, 1); g.rotateY(Math.PI / 4); const mm = mat(); mm.color = color(o.c || '#d9b77a'); mm.roughness = .95;
    mm.map = presetTex('rock', seed + i)[0]; m = new THREE.Mesh(g, mm) }
  else if (k === 'torus') { m = new THREE.Mesh(new THREE.TorusGeometry(r, o.tube || r * .25, 32, 96), mat()) }
  else if (k === 'particles') { m = points(o.kind || 'dust', o.n || 600, seed + i) }
  else if (k === 'orbitline') { const c = new THREE.EllipseCurve(0, 0, r, r * (o.ry ?? 1)).getPoints(160).map(p => new THREE.Vector3(p.x, 0, p.y));
    m = new THREE.Line(new THREE.BufferGeometry().setFromPoints(c), new THREE.LineDashedMaterial({ color: color(o.c || 'cyan'), dashSize: .3, gapSize: .2, transparent: true, opacity: .7 })); m.computeLineDistances() }
  else if (k === 'photo' && A.photos && A.photos[o.search]) {   // gerçek fotoğraf: çerçeveli kart (baskı gibi), gölgeli
    const tex = A.photos[o.search], ar = (tex.image.width || 4) / (tex.image.height || 3), w = o.w || 3, h = w / ar;
    m = new THREE.Group();
    const frame = new THREE.Mesh(new THREE.BoxGeometry(w * 1.04, h * 1.04 + w * .02, .04), new THREE.MeshStandardMaterial({ color: '#f2ede4', roughness: .9 }));
    const pic = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: tex, roughness: .75 }));
    pic.position.z = .021; frame.castShadow = true; pic.userData.photo = frame.userData.photo = true; m.add(frame, pic); m.userData.r = Math.max(w, h) / 2;
  }
  else if (k === 'photo') { m = new THREE.Group() }
  else if (k === 'robot' && A.robot) {   // animasyonlu anlatıcı: el sallar, başını sallar, şaşırır; yükseklik o.h (birim)
    const g = SkeletonUtils.clone(A.robot.scene); g.traverse(n => { if (n.isMesh) { n.castShadow = true; n.frustumCulled = false } });
    const RH = 4.45, s0 = (o.h || 2.2) / RH; g.scale.setScalar(s0); g.position.y = -(o.h || 2.2) / 2;   // robotun bind-pose boyu ~4,45 birim (deri mesh kutusu ilk karede güvenilmez)
    m = new THREE.Group(); m.add(g); m.userData.r = (o.h || 2.2) / 2;
    const mix = new THREE.AnimationMixer(g), clip = n => THREE.AnimationClip.findByName(A.robot.animations, n);
    const seq = (o.acts || [[0, o.act || 'Wave'], [2.2, 'Idle']]).filter(([, n]) => clip(n)).map(([t, n]) => [t, mix.clipAction(clip(n))]);
    m.userData.robot = { mix, seq, face: null };
    g.traverse(n => { if (n.morphTargetDictionary && 'Surprised' in n.morphTargetDictionary) m.userData.robot.face = n });
  }
  else if (k === 'robot') { m = new THREE.Group() }          // fotoğraf yok: sahnede boşluk kalır, uydurma şekil çizilmez
  else if (k === 'arrow') { const a = new THREE.Vector3(...(o.from || [0, 0, 0])), b = new THREE.Vector3(...(o.to || [1, 0, 0])), d = b.clone().sub(a);
    m = new THREE.ArrowHelper(d.clone().normalize(), a, d.length(), color(o.c || 'amber'), Math.min(.6, d.length() * .25), Math.min(.35, d.length() * .14)); m.userData.arrow = { a, d } }
  else m = new THREE.Mesh(new THREE.SphereGeometry(r, 32, 16), mat());
  if (m.isMesh) m.castShadow = m.receiveShadow = true;
  if (k !== 'arrow') m.position.set(...(o.pos || [0, 0, 0]));
  if (o.rot) m.rotation.set(...o.rot.map(x => x * D2R));
  stylize(m, o);
  m.userData.o = o; m.userData.base = m.position.clone(); m.userData.r = m.userData.r || r;
  return m;
}

// Sayfada yüklenmiş <img> nesnelerinden doku yapar (anahtar: spec'teki arama metni). Yüklenemeyen atlanır.
export function setPhotos(imgs) {
  A.photos = A.photos || {};
  for (const [q, img] of Object.entries(imgs)) { try { const t = new THREE.Texture(img); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.needsUpdate = true; A.photos[q] = t } catch (e) { console.error('fotoğraf dokusu yapılamadı: ' + q) } }
}

async function preload() {
  const tl = new THREE.TextureLoader(), rl = new RGBELoader(), pm = new THREE.PMREMGenerator(renderer), u = f => './assets3d/' + f;
  const col = t => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t };
  const jobs = {
    earth: tl.loadAsync(u('earth_atmos_2048.jpg')).then(col), earthN: tl.loadAsync(u('earth_normal_2048.jpg')),
    earthS: tl.loadAsync(u('earth_specular_2048.jpg')), clouds: tl.loadAsync(u('earth_clouds_1024.png')).then(col),
    moon: tl.loadAsync(u('moon_1024.jpg')).then(col),
    envSky: rl.loadAsync(u('quarry_01_1k.hdr')).then(t => pm.fromEquirectangular(t).texture),
    envStudio: rl.loadAsync(u('royal_esplanade_1k.hdr')).then(t => pm.fromEquirectangular(t).texture),
    robot: new GLTFLoader().loadAsync(u('robot.glb')),   // CC0 anlatıcı robot (RobotExpressive, Quaternius)
  };
  for (const [k, pr] of Object.entries(jobs)) { try { A[k] = await pr } catch (e) { console.error('doku yüklenemedi: ' + k) } }
}

// Tema: toon = düz poster gölgelemesi (iki ton, sert geçiş), wire = hologram tel kafes (ışıktan çizgiler + soluk dolgu)
let TOON = null;
function stylize(root, o) {
  if (!TH.mat || TH.mat === 'std') return;
  root.traverse(n => {
    if (!n.isMesh || n.userData.photo || n.material.isShaderMaterial || n.material.isMeshBasicMaterial && n.material.blending === THREE.AdditiveBlending) return;
    const old = n.material;
    if (TH.mat === 'toon') {
      if (!TOON) { TOON = new THREE.DataTexture(new Uint8Array([90, 90, 90, 255, 255, 255, 255, 255]), 2, 1); TOON.minFilter = TOON.magFilter = THREE.NearestFilter; TOON.needsUpdate = true }
      n.material = new THREE.MeshToonMaterial({ color: old.color || new THREE.Color('#fff'), map: old.map || null, gradientMap: TOON, transparent: old.transparent, opacity: old.opacity ?? 1, side: old.side });
    } else if (TH.mat === 'wire') {
      const hue = color(o.c && o.c !== 'muted' ? o.c : 'cyan');
      n.material = new THREE.MeshBasicMaterial({ color: hue, transparent: true, opacity: .07, depthWrite: false, side: THREE.DoubleSide });
      const g = n.geometry.type === 'SphereGeometry' ? new THREE.SphereGeometry(n.geometry.parameters.radius, 28, 18) : n.geometry;
      const lines = new THREE.LineSegments(n.geometry.type === 'SphereGeometry' || n.geometry.type === 'RingGeometry' ? new THREE.WireframeGeometry(g) : new THREE.EdgesGeometry(g, 12),
        new THREE.LineBasicMaterial({ color: hue, transparent: true, opacity: .75, blending: THREE.AdditiveBlending, depthWrite: false }));
      n.add(lines); n.castShadow = false;
    }
  });
}

let readyFlag = false, setupPromise = null;
/** Motor setup() ile tamamen hazır mı (renderer + composer + dokular)? */
export function isReady() { return readyFlag }

/** Tekrar çağrılabilir/eşzamanlı güvenli: aynı promise döner; hata olursa bir sonraki çağrıda yeniden dener. */
export function setup(palette, theme, kalite) {
  if (setupPromise) return setupPromise;
  readyFlag = false;
  setupPromise = doSetup(palette, theme, kalite).then(c => { readyFlag = true; return c }, e => { setupPromise = null; readyFlag = false; throw e });
  return setupPromise;
}

async function doSetup(palette, theme, kalite) {
  PAL = palette || {}; TH = (theme && theme.d3) || {}; KG = (kalite && kalite.gorsel) || {};
  canvas = document.createElement('canvas'); canvas.width = Math.round(W * RS); canvas.height = Math.round(H * RS);
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, alpha: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1); renderer.setSize(canvas.width, canvas.height, false);
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = KG.pozlama ?? 1.05;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  composer = new EffectComposer(renderer); rpass = new RenderPass(new THREE.Scene(), new THREE.PerspectiveCamera());
  bloom = new UnrealBloomPass(new THREE.Vector2(W / 4, H / 4), .55, .5, .82);
  composer.addPass(rpass); composer.addPass(bloom); composer.addPass(new OutputPass());
  grade = new ShaderPass(GRADE); grade.uniforms.contrast.value = KG.kontrast ?? 1; grade.uniforms.saturation.value = KG.doygunluk ?? 1; grade.uniforms.vignette.value = KG.vinyet ?? 0; composer.addPass(grade);
  await preload();
  return canvas;
}

function build(sc, idx) {
  const scene = new THREE.Scene(), seed = idx * 101 + 7, env = sc.env || 'space';
  const lights = environment(scene, env, seed);
  const objs = (sc.objects || []).map((o, i) => { const m = makeObject(o, i, seed); scene.add(m); return m });
  const cam = new THREE.PerspectiveCamera(sc.camera?.fov || 60, W / H, .05, 2000);
  // kamera verilmemişse: en büyük nesneyi dikey ekranın genişliğine sığdır
  if (!sc.camera?.pos) { const R = Math.max(1, ...(sc.objects || []).filter(o => o.k !== 'particles' && o.k !== 'arrow' && (o.k !== 'photo' || (A.photos && A.photos[o.search]))).map(o => (o.k === 'photo' ? (o.w || 3) * .75 : (o.r || 1)) * (o.ring || o.preset === 'saturn' ? 2.3 : 1) + Math.hypot(...(o.pos || [0, 0, 0])))); const hf = Math.atan(Math.tan(cam.fov * D2R / 2) * W / H); sc.camera = Object.assign({}, sc.camera, { pos: [0, R * .35, R * 1.45 / Math.tan(hf)] }) }
  // kahraman nesne: "hero":true işaretli ya da ilk katı nesne; motor onu her karede kadraja oturtur
  const solid = objs.filter(m => !['particles', 'arrow', 'orbitline', 'robot'].includes(m.userData.o.k));   // robot sunucu: kahraman olmaz, ekrana sabitlenir
  const hero = solid.find(m => m.userData.o.hero) || solid[0] || null;
  return sc._3d = { scene, cam, objs, lights, env, hero };
}

// Kahraman nesneyi kadraja oturt (her karede, deterministik): ekranda çapı genişliğin %34-%70'i olsun, merkezi güvenli alanda
// (x 200-880, y 420-1020; altta altyazı ve Shorts arayüzü var). Kamera yalnızca bakış doğrultusunda yaklaşır/uzaklaşır ve
// bakış noktası kahramana doğru kaydırılır; Claude'un yazdığı kamera hareketinin yönü korunur.
function frameHero(S, pos, look, title, side = 0) {   // side: sunucu robot varsa kahraman öbür yana kayar (1 = robot solda)   // title: kanca/kapanış (altında büyük yazı var) -> kahraman daha yukarıda
  const m = S.hero; if (!m || !m.visible) return null;
  m.updateMatrixWorld(true);
  const bx = new THREE.Box3().setFromObject(m.userData.o.preset === 'sun' && m.userData.body ? m.userData.body : m), sz = bx.getSize(new THREE.Vector3());   // gerçek boyut (kutu, fotoğraf, halkalı gezegen)
  const c = bx.getCenter(new THREE.Vector3()), R = Math.max(.05, Math.max(sz.x, sz.y) / 2 * (m.userData.o.k === 'planet' ? .95 : 1));
  const half = Math.tan(S.cam.fov * D2R / 2), halfW = half * W / H;
  // 1) bakış noktasını kahramana yaklaştır (ekran merkezinin biraz üstü hedef)
  const toHero = c.clone().sub(look), lim = R * 1.2;
  if (toHero.length() > lim) look.add(toHero.setLength(toHero.length() - lim));
  // 2) uzaklığı ayarla: ekrandaki yarıçap / yarım genişlik oranı 0.34..0.70
  const d = pos.distanceTo(c), frac = R / (d * halfW);
  const ring = !!(m.userData.o.ring || m.userData.o.preset === 'saturn'); let want = Math.min(title ? (ring ? .9 : .74) : (ring ? .94 : .84), Math.max(title ? (ring ? .84 : .62) : (ring ? .88 : .66), frac));
  if (side) { want *= .72 }   // robotla paylaşılan kadraj   // halkalı gezegende halka kenardan hafif taşabilir: gövde büyük görünsün   // denetçi: 'nesne küçük, ekranın yarısı boş'
  if (Math.abs(want - frac) > 1e-3) { const nd = Math.max(R * 1.25, R / (want * halfW)); const dir = pos.clone().sub(c).normalize(); pos.copy(c).add(dir.multiplyScalar(nd)) }
  // 3) ekran konumu: kahraman merkezi ekranın üst-ortasına (x≈%46, y≈%37; altta altyazı, sağda Shorts butonları var)
  const fwd = look.clone().sub(pos).normalize(), right = new THREE.Vector3().crossVectors(fwd, new THREE.Vector3(0, 1, 0)).normalize(), up = new THREE.Vector3().crossVectors(right, fwd);
  const rel = c.clone().sub(pos), z = rel.dot(fwd);
  if (z > 1e-3) {
    const nx = rel.dot(right) / (z * halfW), ny = rel.dot(up) / (z * half);       // NDC (-1..1)
    const tx = side * .3, ty = title ? .3 : .02;   // kahraman ekranın ortasına yakın: alt yarı boş kalmasın                                                   // hedef: biraz solda, üst-orta
    look.add(right.multiplyScalar((nx - tx) * z * halfW)).add(up.multiplyScalar((ny - ty) * z * half));
  }
  return { c, r: R };
}

// u: sahne içi saniye. Dönen: 2D katmanda çizilecek etiketler [{x,y,text,c,a}]
export function render(sc, idx, u) {
  if (!readyFlag) throw new Error('3D motoru hazır değil: render() öncesi await E3.setup() tamamlanmalı');
  const S = sc._3d || build(sc, idx), dur = sc.dur, labels = [];
  for (const m of S.objs) {
    const o = m.userData.o, base = m.userData.base;
    const appear = o.at ? ease(seg(u, o.at, o.at + .8)) : 1; m.visible = appear > .01;
    let sc0 = o.grow ? THREE.MathUtils.lerp(o.grow.from ?? 0, o.grow.to ?? 1, ease(seg(u, o.grow.at || 0, (o.grow.at || 0) + (o.grow.dur || 1.5)))) : 1;
    if (o.k !== 'arrow' && o.k !== 'particles' && o.k !== 'orbitline') m.scale.setScalar(Math.max(.001, sc0 * (o.at ? .6 + .4 * appear : 1)));
    const p = base.clone();
    if (o.move) { const f = ease(seg(u, o.move.at || 0, (o.move.at || 0) + (o.move.dur || 2))); p.lerp(new THREE.Vector3(...o.move.to), f) }
    if (o.orbit) { const a = ((o.orbit.phase || 0) + (o.orbit.speed ?? 30) * u) * D2R, c = o.orbit.center || [0, 0, 0], R = o.orbit.r || 4;
      p.set(c[0] + R * Math.cos(a), c[1], c[2] + R * Math.sin(a) * (o.orbit.ry ?? 1)) }
    if (o.bob) p.y += Math.sin(u * 2.2 + base.x) * o.bob;
    if (m.userData.robot) {   // deterministik animasyon: aktif klibi sahne saniyesine göre konumla (paralel işçilerde aynı kare)
      const R = m.userData.robot; let cur = R.seq[0];
      for (const st of R.seq) if (u >= st[0]) cur = st;
      for (const [, ac] of R.seq) { ac.enabled = ac === cur[1]; ac.setEffectiveWeight(ac === cur[1] ? 1 : 0); ac.play() }
      if (cur) { const d = cur[1].getClip().duration || 1; cur[1].time = Math.max(0, u - cur[0]) % d }
      R.mix.update(0);
      if (R.face && o.face) R.face.morphTargetInfluences[R.face.morphTargetDictionary[o.face] ?? 0] = .9;
    }
    if (o.ringFade && m.userData.ringMesh) { const rf = o.ringFade === true ? {} : o.ringFade; m.userData.ringMesh.material.opacity = 1 - ease(seg(u, rf.at ?? .4, (rf.at ?? .4) + (rf.dur ?? Math.max(1, dur - 1)))) }   // halkalar gözümüzün önünde silinir
    if (o.k !== 'arrow') m.position.copy(p);
    const spin = (o.spin ?? (o.k === 'planet' ? 12 : 0)) * D2R * u;
    if (o.k === 'planet') { m.userData.body.rotation.y = spin; if (m.userData.clouds) m.userData.clouds.rotation.y = spin * 1.25 + .3 }
    else if (spin) m.rotation.y = (o.rot ? o.rot[1] * D2R : 0) + spin;
    if (o.k === 'particles') { const kind = m.userData.kind; if (kind !== 'stars') m.position.y = base.y + (kind === 'bubbles' ? 1 : kind === 'snow' ? -1 : .15) * (u % 30) }
    if (o.k === 'arrow') { const { a, d } = m.userData.arrow, f = ease(seg(u, o.at || 0, (o.at || 0) + .8)); m.setLength(Math.max(.01, d.length() * f), Math.min(.6, d.length() * .25) * f + .001, Math.min(.35, d.length() * .14) * f + .001) }
    if (o.label && m.visible) {   // etiketi nesnenin üst kenarına yerleştir
      const top = p.clone(); top.y += (m.userData.r || .5) * sc0 * (o.k === 'planet' ? 1.15 : 1) + .2; if (o.k === 'arrow') top.copy(new THREE.Vector3(...o.to));
      labels.push({ v: top, text: o.label, c: o.lc || 'white', a: appear * seg(u, (o.at || 0) + .3, (o.at || 0) + .9) });
    }
  }
  for (const ch of S.scene.children) if (ch.userData.ray !== undefined) ch.material.opacity = .04 + .03 * Math.sin(u * 1.3 + ch.userData.ray * 1.7);
  // kamera: varsayılan nesneleri çerçeveler; "to" ile sahne boyunca kayar, "orbit" ile etrafında döner
  u = u - (sc.t0 || 0);   // ikinci çekim (shot 2): nesneler kaldığı yerden sürer (yukarıda tam süre), kamera kendi hareketine baştan başlar (u)
  const c = sc.camera || {}, easeCam = KG.kamera_baslangic_hizi === false ? ease : (x => 1 - Math.pow(1 - clamp(x), 2)),   // ease-out: hareket ilk karede başlar (ease(x)=4x³ ilk saniyede ~durur)
    f = easeCam(seg(u, c.at || 0, (c.at || 0) + (c.dur || dur)));
  const pos0 = new THREE.Vector3(...(c.pos || [0, 1.5, 9])), look0 = new THREE.Vector3(...(c.look || [0, 0, 0]));
  const pos = c.to?.pos ? pos0.clone().lerp(new THREE.Vector3(...c.to.pos), f) : pos0, look = c.to?.look ? look0.clone().lerp(new THREE.Vector3(...c.to.look), f) : look0;
  if (!c.to?.pos && !c.orbit && KG.kamera_it) pos.lerp(look, KG.kamera_it * seg(u, 0, dur));
  if (!c.orbit && !c.to?.pos) { const rel = pos.clone().sub(look); rel.applyAxisAngle(new THREE.Vector3(0, 1, 0), (idx % 2 ? -1 : 1) * 30 * D2R * (u / Math.max(dur, .1))); pos.copy(look).add(rel) }   // kamera verilmemişse varsayılan yavaş dolanma: sahne durağan kalmasın   // kamera verilmemiş/sabitse: çekim boyunca kadrajın %14'ü kadar yavaş yaklaşma
  if (c.orbit) { const a = c.orbit * D2R * (u / dur), rel = pos.clone().sub(look); rel.applyAxisAngle(new THREE.Vector3(0, 1, 0), a); pos.copy(look).add(rel) }
  if (sc.shot === 2) { const rel = pos.clone().sub(look); rel.applyAxisAngle(new THREE.Vector3(0, 1, 0), (idx % 2 ? -1 : 1) * 38 * D2R); rel.multiplyScalar(.8); rel.y += rel.length() * .12; pos.copy(look).add(rel) }   // açı değişimi: gerçek kesme
  pos.x += Math.sin(u * .7) * .04; pos.y += Math.sin(u * .9 + 1) * .03;   // el kamerası gibi hafif nefes
  const bots = S.objs.filter(m => m.userData.robot);
  const hb = frameHero(S, pos, look, sc.type === 'hook' || sc.type === 'outro', bots.length ? (bots[0].userData.o.side === 'right' ? -1 : 1) : 0);
  S.cam.position.copy(pos); S.cam.lookAt(look); S.cam.updateMatrixWorld();
  for (const m of bots) {   // sunucu robot: ekranın alt köşesine sabit (kamera uzayında), kameraya dönük; dünya konumu (pos) yok sayılır
    const o = m.userData.o, sideX = o.side === 'right' ? 1 : -1, d = 6, half = Math.tan(S.cam.fov * D2R / 2), hw = half * W / H;
    const fwd = new THREE.Vector3(); S.cam.getWorldDirection(fwd); const right = new THREE.Vector3().setFromMatrixColumn(S.cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(S.cam.matrixWorld, 1);
    const hgt = ((sc.type === 'hook' || sc.type === 'outro') ? .28 : .34) * 2 * half * d;   // ekran yüksekliğinin ~%34'ü
    m.scale.setScalar(hgt / (o.h || 2.2));
    m.position.copy(S.cam.position).addScaledVector(fwd, d).addScaledVector(right, sideX * .56 * hw * d).addScaledVector(up, ((sc.type === 'hook' || sc.type === 'outro') ? .12 : -.08) * half * d);   // kanca/kapanışta yazının üstünde
    m.quaternion.copy(S.cam.quaternion); m.rotateY(sideX * .45 + Math.sin(u * .8) * .1);   // yüzü kameraya, hafif kahramana dönük
    m.updateMatrixWorld(true);
  }
  const hasSun = (sc.objects || []).some(o => o.k === 'planet' && o.preset === 'sun');
  rpass.scene = S.scene; rpass.camera = S.cam; bloom.strength = TH.bloom ?? (hasSun ? .35 : (S.env === 'space' ? .7 : .35));
  composer.render();
  let hero = null;
  if (hb) { const v = hb.c.clone().project(S.cam); hero = { x: (v.x * .5 + .5) * W, y: (-v.y * .5 + .5) * H, r: hb.r / (S.cam.position.distanceTo(hb.c) * Math.tan(S.cam.fov * D2R / 2)) * H / 2 } }
  return { canvas, hero, labels: labels.map(l => { const v = l.v.clone().project(S.cam); return { x: (v.x * .5 + .5) * W, y: (-v.y * .5 + .5) * H, text: l.text, c: l.c, a: l.a, vis: v.z < 1 } }) };
}

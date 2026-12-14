/**
 * Sign-in backdrop (three.js): exam sheets with question bars and dotted answer lines drift
 * apart and settle back into one neat, aligned stack, slowly and on a loop: the product's
 * job shown as motion. Decorative only (aria-hidden, no text, no exam content).
 * Performance and safety:
 *  - loaded with React.lazy, so three.js is downloaded only on the signed-out screens and only
 *    on wide screens (the panel is hidden on phones);
 *  - pixel ratio capped at 1.75, rendering stops while the tab is hidden;
 *  - one still frame (the aligned stack) when the user prefers reduced motion;
 *  - if WebGL is unavailable nothing is drawn and the CSS gradient remains;
 *  - every geometry, material, texture and the WebGL context are released on unmount.
 * The textures are drawn on a <canvas> in memory (no images are fetched).
 * Used by: pages/Auth.tsx (AuthFrame side panel).
 */
import { useEffect, useRef } from 'react';
import * as THREE from 'three';

const SHEETS = 7;
const PAGE_W = 1.7;
const PAGE_H = PAGE_W * (14 / 8.5); // Legal paper proportions

function sheetTexture(seed: number): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = Math.round(512 * (14 / 8.5));
  const g = c.getContext('2d')!;
  let s = seed * 9301 + 49297;
  const rnd = () => ((s = (s * 9301 + 49297) % 233280) / 233280);
  g.fillStyle = '#fbfcff';
  g.fillRect(0, 0, c.width, c.height);
  // header line: title bar and "Page N of M" bar, centred
  g.fillStyle = '#c9d3ec';
  g.fillRect(150, 38, 212, 10);
  const bar = (x: number, y: number, w: number, h = 9, col = '#d5dcee') => { g.fillStyle = col; g.fillRect(x, y, w, h); };
  let y = 92;
  let q = 0;
  while (y < c.height - 90) {
    q += 1;
    bar(44, y, 14, 9, '#8da2d8'); // question number
    bar(68, y, 250 + rnd() * 140, 9, '#b7c3e3');
    bar(452, y, 18, 9, '#8da2d8'); // marks, flush right
    y += 24;
    if (rnd() > 0.45) { bar(68, y, 200 + rnd() * 160); y += 22; }
    const lines = 2 + Math.floor(rnd() * 3); // dotted answer lines
    g.fillStyle = '#9fb0db';
    for (let l = 0; l < lines; l += 1) {
      y += 24;
      for (let x = 68; x < 470; x += 9) g.fillRect(x, y, 3, 3);
    }
    y += q % 3 === 0 ? 46 : 36;
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

type Pose = { p: THREE.Vector3; r: THREE.Euler };

export default function PaperScene() {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' });
    } catch {
      return; // no WebGL: keep the CSS background
    }
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    renderer.setClearColor(0x000000, 0);
    renderer.domElement.setAttribute('aria-hidden', 'true');
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
    camera.position.set(0, 0.3, 11.5);

    scene.add(new THREE.AmbientLight(0xc8d6ff, 1.0));
    const key = new THREE.DirectionalLight(0xffffff, 1.6);
    key.position.set(-4, 6, 8);
    scene.add(key);
    const rim = new THREE.PointLight(0x4f7dff, 26, 18);
    rim.position.set(4, -2, 3);
    scene.add(rim);

    const group = new THREE.Group();
    group.position.set(2.7, -0.3, 0); // right edge, clear of the headline
    scene.add(group);

    const geometry = new THREE.PlaneGeometry(PAGE_W, PAGE_H);
    const textures: THREE.Texture[] = [];
    const materials: THREE.Material[] = [];
    const sheets: { mesh: THREE.Mesh; loose: Pose; stacked: Pose; phase: number }[] = [];
    for (let i = 0; i < SHEETS; i += 1) {
      const map = sheetTexture(i + 1);
      textures.push(map);
      const mat = new THREE.MeshStandardMaterial({ map, color: 0xe4eaff, roughness: 0.85, metalness: 0, side: THREE.DoubleSide });
      materials.push(mat);
      const mesh = new THREE.Mesh(geometry, mat);
      group.add(mesh);
      const a = (i / SHEETS) * Math.PI * 2;
      sheets.push({
        mesh,
        loose: {
          p: new THREE.Vector3(Math.cos(a) * 1.4 + 0.3, Math.sin(a) * 2.0, -1.4 + (i % 3) * 0.6),
          r: new THREE.Euler(0.35 * Math.sin(a * 2), 0.55 * Math.cos(a), 0.5 * Math.sin(a + 1)),
        },
        stacked: {
          p: new THREE.Vector3(0, 0, -i * 0.06),
          r: new THREE.Euler(-0.16, -0.55, 0.07),
        },
        phase: i * 0.37,
      });
    }

    // a faint field of drifting dots (the dotted-line motif)
    const N = 160;
    const pos = new Float32Array(N * 3);
    for (let i = 0; i < N; i += 1) {
      pos[i * 3] = (Math.random() - 0.5) * 14;
      pos[i * 3 + 1] = (Math.random() - 0.5) * 9;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 6 - 2;
    }
    const dotsGeo = new THREE.BufferGeometry();
    dotsGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const dotsMat = new THREE.PointsMaterial({ color: 0x7da2ff, size: 0.035, transparent: true, opacity: 0.55, depthWrite: false });
    const dots = new THREE.Points(dotsGeo, dotsMat);
    scene.add(dots);

    const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
    const onMove = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      pointer.tx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      pointer.ty = ((e.clientY - r.top) / r.height - 0.5) * 2;
    };
    window.addEventListener('pointermove', onMove, { passive: true });

    const resize = () => {
      const w = Math.max(1, el.clientWidth);
      const h = Math.max(1, el.clientHeight);
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    const smooth = (t: number) => t * t * (3 - 2 * t);
    const tmpQ = new THREE.Quaternion();
    const qa = new THREE.Quaternion();
    const qb = new THREE.Quaternion();
    const pose = (time: number) => {
      // 0 = scattered, 1 = aligned; holds aligned for a while on each cycle
      const cycle = (Math.sin(time * 0.32 - Math.PI / 2) + 1) / 2;
      sheets.forEach((s, i) => {
        const k = smooth(Math.min(1, Math.max(0, cycle * 1.35 - i * 0.045)));
        const float = still ? 0 : Math.sin(time * 0.9 + s.phase) * 0.06 * (1 - k * 0.7);
        s.mesh.position.lerpVectors(s.loose.p, s.stacked.p, k);
        s.mesh.position.y += float;
        qa.setFromEuler(s.loose.r);
        qb.setFromEuler(s.stacked.r);
        tmpQ.slerpQuaternions(qa, qb, k);
        s.mesh.quaternion.copy(tmpQ);
      });
      pointer.x += (pointer.tx - pointer.x) * 0.04;
      pointer.y += (pointer.ty - pointer.y) * 0.04;
      group.rotation.y = pointer.x * 0.12;
      group.rotation.x = pointer.y * 0.06;
      dots.rotation.y = time * 0.02;
      dots.position.y = Math.sin(time * 0.2) * 0.15;
    };

    let raf = 0;
    const clock = new THREE.Clock();
    const frame = () => {
      raf = requestAnimationFrame(frame);
      if (document.hidden) return;
      pose(clock.getElapsedTime());
      renderer.render(scene, camera);
    };
    if (still) {
      pose(Math.PI / 0.32); // the aligned stack
      renderer.render(scene, camera);
    } else {
      frame();
    }

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      window.removeEventListener('pointermove', onMove);
      geometry.dispose();
      dotsGeo.dispose();
      dotsMat.dispose();
      materials.forEach((mat) => mat.dispose());
      textures.forEach((t) => t.dispose());
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
    };
  }, []);

  return <div ref={host} className="auth-scene" aria-hidden="true" />;
}

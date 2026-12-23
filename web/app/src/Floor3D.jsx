/* The sorting floor: every table and job is a station, every dependency a belt, and parcels carry the data. */
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { layout } from "./graph.js";
import { label } from "./names.js";
import { still } from "./util.js";

const GAP_X = 3.4, GAP_Z = 2.15, PER_BELT = 5;
const COLOR = { ok: "#a77be6", signal: "#ffc08a", affected: "#e5675a", cause: "#ff3b26", seen: "#cdb0f7" };
const PARCEL = new THREE.Color("#ffa15a"), BAD = new THREE.Color("#ff3b26"), c = new THREE.Color();

function belt(curve, width) {
  const n = 28, pos = [], uv = [], idx = [], p = new THREE.Vector3(), t = new THREE.Vector3(), len = curve.getLength();
  for (let i = 0; i <= n; i++) {
    curve.getPointAt(i / n, p); curve.getTangentAt(i / n, t);
    const nx = -t.z, nz = t.x, l = Math.hypot(nx, nz) || 1, w = width / 2 / l;
    pos.push(p.x + nx * w, p.y, p.z + nz * w, p.x - nx * w, p.y, p.z - nz * w);
    uv.push(0, (i / n) * len * 1.6, 1, (i / n) * len * 1.6);
    if (i < n) { const a = i * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}

function stripes() {
  const e = document.createElement("canvas"); e.width = 16; e.height = 32;
  const x = e.getContext("2d"); x.fillStyle = "#5a2a96"; x.fillRect(0, 0, 16, 32); x.fillStyle = "#6d3bb0"; x.fillRect(0, 0, 16, 5);
  const t = new THREE.CanvasTexture(e); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export default function Floor3D({ edges, states = {}, focus, labels = "key", shift = 0, zoom = 1, turn = false, className = "", onFail }) {
  const host = useRef(null), live = useRef({}), tags = useRef(null);
  live.current = { states, focus, labels, shift, zoom };

  useEffect(() => {
    const el = host.current, g = layout(edges);
    if (!g.nodes.length) return;
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch { onFail?.(); return; }
    const calm = still();
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    el.prepend(renderer.domElement);
    Object.assign(renderer.domElement.style, { display: "block", position: "absolute", inset: "0", width: "100%", height: "100%" });

    const scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, -200, 400), target = new THREE.Vector3();
    cam.position.set(24, 27, 36);
    scene.add(new THREE.HemisphereLight("#f4e9ff", "#4a1a86", 2.1));
    const sun = new THREE.DirectionalLight("#fff1e2", 2.6); sun.position.set(-14, 26, 12); sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03;
    const W = g.cols * GAP_X, D = g.rows * GAP_Z, R = Math.max(W, D) * 0.75;
    Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: 1, far: 90 }); scene.add(sun);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.ShadowMaterial({ color: "#12022a", opacity: 0.42 }));
    ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);

    const at = {}, stations = [], trash = [];
    const box = new RoundedBoxGeometry(1.5, 1, 1.15, 4, 0.16), lamp = new THREE.SphereGeometry(0.13, 16, 12);
    g.nodes.forEach((n, i) => {
      const h = n.starts ? 1.35 : n.ends ? 0.75 : 1, pos = new THREE.Vector3((n.x - (g.cols - 1) / 2) * GAP_X, 0, n.y * GAP_Z);
      const m = new THREE.Mesh(box, new THREE.MeshStandardMaterial({ color: COLOR.ok, roughness: 0.55 }));
      m.scale.y = h; m.position.copy(pos).setY(h / 2); m.castShadow = m.receiveShadow = true;
      const l = new THREE.Mesh(lamp, new THREE.MeshBasicMaterial({ color: "#fff" })); l.position.copy(pos).setY(h + 0.16);
      scene.add(m, l); at[n.name] = pos; stations.push({ ...n, m, l, h, pos, up: calm ? 1 : 0, delay: n.x * 0.09 + i * 0.008 });
    });
    const stripe = stripes(), beltMat = new THREE.MeshStandardMaterial({ map: stripe, roughness: 0.8, side: THREE.DoubleSide });
    const belts = g.links.map(([a, b]) => {
      const p = at[a], q = at[b], mid = (q.x - p.x) * 0.5, y = 0.32;
      const curve = new THREE.CubicBezierCurve3(new THREE.Vector3(p.x, y, p.z), new THREE.Vector3(p.x + mid, y, p.z), new THREE.Vector3(q.x - mid, y, q.z), new THREE.Vector3(q.x, y, q.z));
      const m = new THREE.Mesh(belt(curve, 0.52), beltMat); m.castShadow = m.receiveShadow = true; scene.add(m); trash.push(m.geometry);
      return { a, b, curve, speed: 0.75 / curve.getLength(), off: Math.random() };
    });
    const parcels = new THREE.InstancedMesh(new RoundedBoxGeometry(0.34, 0.27, 0.34, 2, 0.035), new THREE.MeshStandardMaterial({ roughness: 0.7 }), Math.max(1, belts.length * PER_BELT));
    parcels.castShadow = true; parcels.frustumCulled = false; scene.add(parcels);

    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 1.25, 2.9, 40, 1, true), new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { k: { value: 0 } },
      vertexShader: "varying float h; void main(){ h = uv.y; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }",
      fragmentShader: "varying float h; uniform float k; void main(){ gl_FragColor = vec4(1.,.55,.2,(.16+(1.-h)*.4)*k); }" }));
    beam.position.y = 1.55;
    const halo = new THREE.Mesh(new THREE.TorusGeometry(1.25, 0.055, 12, 64), new THREE.MeshBasicMaterial({ color: "#ff9a4a", transparent: true })); halo.rotation.x = Math.PI / 2; halo.position.y = 0.06;
    scene.add(beam, halo);
    // the detective: a small parcel drone that flies to the station it is looking at
    const drone = new THREE.Group(), skin = (color) => new THREE.MeshStandardMaterial({ color, roughness: 0.5 });
    const part = (geo, mat, x, y, z) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; drone.add(m); return m; };
    part(new RoundedBoxGeometry(0.92, 0.62, 0.72, 3, 0.12), skin("#f0b077"), 0, 0, 0); part(new THREE.BoxGeometry(0.2, 0.64, 0.74), skin("#ff7a1a"), 0, 0, 0);
    const lens = part(new THREE.CylinderGeometry(0.2, 0.24, 0.16, 24), skin("#ffffff"), 0, -0.02, 0.4); lens.rotation.x = Math.PI / 2; part(new THREE.SphereGeometry(0.13, 16, 12), new THREE.MeshBasicMaterial({ color: "#5fe0a4" }), 0, -0.02, 0.46);
    const rotors = [[-0.62, -0.45], [0.62, -0.45], [-0.62, 0.45], [0.62, 0.45]].map(([x, z]) => { part(new THREE.BoxGeometry(0.34, 0.07, 0.07), skin("#8a4be0"), x * 0.75, 0.3, z * 0.8); return part(new THREE.BoxGeometry(0.66, 0.03, 0.09), skin("#ffffff"), x, 0.42, z); });
    drone.position.set(stations[0].pos.x, 3.3, stations[0].pos.z); drone.scale.setScalar(1.25); scene.add(drone);
    // trucks wait where the data leaves the floor
    stations.filter((s) => s.ends).forEach((s) => { const t = new THREE.Group(), add = (w, hh, d, color, x, y) => { const m = new THREE.Mesh(new RoundedBoxGeometry(w, hh, d, 2, 0.05), skin(color)); m.position.set(x, y, 0); m.castShadow = true; t.add(m); };
      add(1.15, 0.72, 0.7, "#ffffff", 0, 0.52); add(0.42, 0.52, 0.66, "#ff7a1a", 0.82, 0.42); add(1.55, 0.14, 0.6, "#20063f", 0.2, 0.1); t.position.set(s.pos.x + 1.95, 0, s.pos.z); scene.add(t); });
    const lines = new THREE.GridHelper(120, 60, "#5a2a96", "#5a2a96"); lines.material.transparent = true; lines.material.opacity = 0.28; lines.position.y = -0.01; scene.add(lines);

    const orbit = new OrbitControls(cam, renderer.domElement);
    Object.assign(orbit, { enableZoom: false, enablePan: false, enableDamping: true, minPolarAngle: 0.5, maxPolarAngle: 1.15, enabled: matchMedia("(pointer: fine)").matches, autoRotate: turn && !calm, autoRotateSpeed: 0.25 });
    if (!orbit.enabled) renderer.domElement.style.touchAction = "pan-y";
    orbit.target.copy(target);

    const tagEls = Object.fromEntries(stations.map((s) => { const d = document.createElement("div"); d.textContent = label(s.name); d.className = "absolute left-0 top-0 rounded px-1.5 py-0.5 text-xs font-semibold whitespace-nowrap transition-opacity duration-300"; const real = document.createElement("small"); real.textContent = s.name; real.className = "block font-normal opacity-80"; real.hidden = true; d.append(real); tags.current.append(d); return [s.name, d]; }));
    let w = 0, h = 0, hover = null;
    const size = () => { w = el.clientWidth; h = el.clientHeight; renderer.setSize(w, h, false); };
    const seen = new ResizeObserver(size); seen.observe(el); size();
    const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
    const move = (e) => { const b = el.getBoundingClientRect(); mouse.set(((e.clientX - b.left) / w) * 2 - 1, -((e.clientY - b.top) / h) * 2 + 1); ray.setFromCamera(mouse, cam); const hit = ray.intersectObjects(stations.map((s) => s.m))[0]; hover = hit ? stations.find((s) => s.m === hit.object).name : null; };
    const leave = () => { hover = null; };
    el.addEventListener("pointermove", move); el.addEventListener("pointerleave", leave);

    const m4 = new THREE.Matrix4(), p = new THREE.Vector3(), tan = new THREE.Vector3(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), one = new THREE.Vector3(1, 1, 1), none = new THREE.Vector3(0, 0, 0), v = new THREE.Vector3();
    const corners = stations.flatMap((s) => [[-1.1, 0, 0.9], [s.ends ? 3.4 : 1.1, 0, 0.9], [s.ends ? 3.4 : 1.1, 0.5, -0.9], [-1.1, s.h + 1.7, -0.9], [1.1, s.h + 1.7, -0.9]].map(([x, y, z]) => new THREE.Vector3(s.pos.x + x, y, s.pos.z + z)));
    let half = 0, midX = 0, midY = 0, frame = 0, visible = true, last = performance.now(), time = 0, slow = 0, detail = renderer.getPixelRatio();
    const watch = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }); watch.observe(el);

    const tick = (now) => {
      frame = requestAnimationFrame(tick);
      const gap = (now - last) / 1000, dt = Math.min(gap, 0.4); last = now;
      if (!visible || !w || !h) { slow = 0; return; }
      // no graphics card: keep the motion in real time and draw fewer pixels
      slow = gap > 0.06 ? slow + 1 : 0;
      if (slow > 5 && detail > 0.9) { detail = Math.max(0.9, detail * 0.65); slow = 0; renderer.shadowMap.autoUpdate = false; renderer.setPixelRatio(detail); renderer.setSize(w, h, false); }
      const ease = (x) => 1 - (1 - x) ** (dt * 60);
      time += dt;
      const L = live.current;
      orbit.update(); cam.updateMatrixWorld();
      // fit the whole floor, whatever the shape of the graph and the window
      let left = 1e9, right = -1e9, lo = 1e9, hi = -1e9;
      corners.forEach((k) => { v.copy(k).applyMatrix4(cam.matrixWorldInverse); left = Math.min(left, v.x); right = Math.max(right, v.x); lo = Math.min(lo, v.y); hi = Math.max(hi, v.y); });
      const free = 1 - Math.abs(L.shift), want = Math.max((hi - lo) / 2, (right - left) / 2 / ((w * free) / h)) / L.zoom;
      half = half ? half + (want - half) * ease(0.08) : want; midY = midY ? midY + ((hi + lo) / 2 - midY) * ease(0.08) : (hi + lo) / 2; midX = midX ? midX + ((right + left) / 2 - midX) * ease(0.08) : (right + left) / 2;
      const a = w / h, sx = midX - L.shift * half * a;
      Object.assign(cam, { left: -half * a + sx, right: half * a + sx, top: half + midY, bottom: -half + midY }); cam.updateProjectionMatrix();

      stations.forEach((s) => {
        const st = L.states[s.name] || "ok", k = s.up < 1 ? (s.up = Math.min(1, Math.max(0, (time - s.delay) * 2.4))) : 1, e = k >= 1 ? 1 : 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2;
        const jolt = st === "cause" && !calm ? 0.05 * Math.sin(time * 9) : 0, lift = hover === s.name ? 0.14 : 0;
        s.m.scale.set(1, Math.max(0.001, s.h * e), 1); s.m.position.y = (s.h * e) / 2 + lift + Math.max(0, jolt); s.l.position.y = s.h * e + 0.16 + lift;
        s.m.material.color.lerp(c.set(COLOR[st] || COLOR.ok), ease(0.12));
        s.m.material.emissive.set(st === "cause" ? "#8a1206" : "#000").multiplyScalar(st === "cause" ? 0.6 + 0.4 * Math.sin(time * 5) : 0);
        s.l.material.color.set(st === "cause" || st === "affected" ? "#ff3b26" : st === "signal" ? "#ffb070" : "#9dffcf");
        s.l.scale.setScalar(st === "cause" ? 1.5 + 0.6 * Math.sin(time * 5) : 1);
      });
      if (!calm) stripe.offset.y -= dt * 0.75 * 1.6 / 1;
      belts.forEach((b, i) => {
        const bad = ["cause", "affected"].includes(L.states[b.a]);
        for (let j = 0; j < PER_BELT; j++) {
          const u = (b.off + j / PER_BELT + time * b.speed) % 1, show = u > 0.1 && u < 0.9 && time > 1.1 && !(bad && j % 2);
          b.curve.getPointAt(u, p); b.curve.getTangentAt(u, tan); p.y += 0.15;
          q.setFromAxisAngle(up, Math.atan2(-tan.z, tan.x) + (bad ? 0.35 * Math.sin(j * 9 + i) : 0));
          parcels.setMatrixAt(i * PER_BELT + j, m4.compose(p, q, show || (calm && u > 0.1 && u < 0.9) ? one : none));
          parcels.setColorAt(i * PER_BELT + j, bad ? BAD : PARCEL);
        }
      });
      parcels.instanceMatrix.needsUpdate = true; parcels.instanceColor.needsUpdate = true;

      const f = at[L.focus] || at[Object.keys(L.states).find((n) => L.states[n] === "cause")], k = beam.material.uniforms.k;
      if (f) { const s = calm || k.value < 0.02 ? 1 : ease(0.14); beam.position.x += (f.x - beam.position.x) * s; beam.position.z += (f.z - beam.position.z) * s; }
      k.value += ((f ? 1 : 0) - k.value) * ease(0.1); halo.position.x = beam.position.x; halo.position.z = beam.position.z;
      halo.scale.setScalar(1 + 0.08 * Math.sin(time * 4)); halo.material.opacity = k.value;
      const dx = beam.position.x - drone.position.x, dz = beam.position.z - drone.position.z;
      if (f || k.value > 0.02) { const s = calm ? 1 : ease(0.09); drone.position.x += dx * s; drone.position.z += dz * s; }
      if (!calm) { drone.position.y = 3.35 + 0.12 * Math.sin(time * 2.6); drone.rotation.z += (-dx * 0.05 - drone.rotation.z) * ease(0.1); drone.rotation.x += (dz * 0.05 - drone.rotation.x) * ease(0.1); rotors.forEach((r, i) => { r.rotation.y = time * (i % 2 ? 26 : -26); }); }
      drone.rotation.y = 0.58;
      renderer.render(scene, cam);

      stations.forEach((s) => {
        const st = L.states[s.name], strong = st === "cause" || L.focus === s.name || hover === s.name, on = L.labels === "all" ? w > 700 || strong || st : strong || st === "signal", d = tagEls[s.name];
        v.copy(s.pos).setY(s.h + 0.55).project(cam);
        d.style.opacity = on && time > 1 ? 1 : 0; d.style.zIndex = strong ? 3 : 1; d.lastChild.hidden = !(hover === s.name || L.focus === s.name || st === "cause");
        d.style.transform = `translate(${((v.x + 1) / 2) * w}px, ${((1 - v.y) / 2) * h}px) translate(-50%, -100%)`;
        d.style.background = st === "cause" ? "#ff3b26" : L.focus === s.name ? "#ff7a1a" : st === "affected" ? "#7c2030" : "rgba(33,6,66,.78)";
        d.style.color = L.focus === s.name && st !== "cause" ? "#20162e" : "#fff";
      });
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame); seen.disconnect(); watch.disconnect(); orbit.dispose();
      el.removeEventListener("pointermove", move); el.removeEventListener("pointerleave", leave);
      scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose?.(); }); trash.forEach((x) => x.dispose()); stripe.dispose();
      renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove(); tags.current?.replaceChildren();
    };
  }, [edges]);

  return <div ref={host} className={`relative overflow-hidden ${className}`} role="img" aria-label="Map of the data platform. The broken part is red."><div ref={tags} className="pointer-events-none absolute inset-0" aria-hidden="true" /></div>;
}

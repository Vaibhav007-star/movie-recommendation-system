import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export class CinemaGalaxy3D {
  constructor(container, onHover) {
    this.container = container;
    this.onHover = onHover;
    this.pickables = [];
    this.raycaster = new THREE.Raycaster();
    this.pointer = new THREE.Vector2();

    try {
      this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (e) {
      container.innerHTML = '<div style="display:grid;place-items:center;height:100%;color:var(--text-muted)">WebGL unavailable.</div>';
      return;
    }

    const w = container.clientWidth || 420;
    const h = container.clientHeight || 480;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 200);
    this.camera.position.set(4.8, 3.4, 5.2);
    this.renderer.setSize(w, h);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    container.prepend(this.renderer.domElement);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.scene.add(new THREE.AmbientLight(0xffffff, 0.9));

    this.bgGroup = new THREE.Group();
    this.constGroup = new THREE.Group();
    this.scene.add(this.bgGroup, this.constGroup);

    this.renderer.domElement.addEventListener('pointermove', (e) => {
      const rect = this.renderer.domElement.getBoundingClientRect();
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      this.raycaster.setFromCamera(this.pointer, this.camera);
      const hits = this.raycaster.intersectObjects(this.pickables, false);
      if (hits.length > 0) this.onHover(hits[0].object.userData.label);
    });

    this.animate();
  }

  setStars(items) {
    if (!this.renderer) return;
    const pos = [];
    (items || []).forEach((m) => pos.push(m.xyz[0], m.xyz[1], m.xyz[2]));
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    this.bgGroup.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.04, color: 0x64748b, transparent: true, opacity: 0.45 })));
  }

  highlightConstellation(seed, recs) {
    if (!this.renderer || !seed) return;
    while (this.constGroup.children.length > 0) {
      const o = this.constGroup.children.pop();
      o.geometry?.dispose();
      o.material?.dispose();
    }
    this.pickables = [];

    const sVec = new THREE.Vector3(...seed.xyz);
    const sMesh = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.16, 1),
      new THREE.MeshBasicMaterial({ color: 0xf59e0b })
    );
    sMesh.position.copy(sVec);
    sMesh.userData = { label: `SEED: ${seed.title} (${seed.year})` };
    this.constGroup.add(sMesh);
    this.pickables.push(sMesh);

    (recs || []).forEach((r) => {
      const rVec = new THREE.Vector3(...r.xyz);
      const rMesh = new THREE.Mesh(
        new THREE.SphereGeometry(0.1, 12, 12),
        new THREE.MeshBasicMaterial({ color: 0x22d3ee })
      );
      rMesh.position.copy(rVec);
      rMesh.userData = { label: `${r.title} (${r.year}) · match ${(r.match_score * 100).toFixed(1)}%` };
      this.constGroup.add(rMesh);
      this.pickables.push(rMesh);

      const lineGeo = new THREE.BufferGeometry().setFromPoints([sVec, rVec]);
      this.constGroup.add(new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: 0x22d3ee, transparent: true, opacity: 0.7 })));
    });
  }

  animate() {
    if (!this.renderer) return;
    requestAnimationFrame(() => this.animate());
    this.controls.update();
    this.renderer.render(this.scene, this.camera);
  }
}

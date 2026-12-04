import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const options = JSON.parse(document.querySelector('#data').textContent);
const host = document.querySelector('#view');
const error = document.querySelector('#error');
const selector = document.querySelector('#options');
let scene, camera, renderer, controls, group, meshes = [], selected, current;
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
const fmt = n => Math.round(n * 1000) / 1000;
const commonBounds = new THREE.Box3();
for (const o of options) {
  commonBounds.expandByPoint(new THREE.Vector3(0,0,0));
  commonBounds.expandByPoint(new THREE.Vector3(o.footprint.width,o.footprint.depth,0));
  commonBounds.expandByPoint(new THREE.Vector3(...o.bounds.min));
  commonBounds.expandByPoint(new THREE.Vector3(...o.bounds.max));
}
let activeView = 'iso';

function choose(id) {
  selected = id;
  meshes.forEach(m => m.material.emissive.setHex(m.userData.id === id ? 0x554000 : 0));
  document.querySelectorAll('tr[data-id]').forEach(r => r.classList.toggle('selected', r.dataset.id === id));
  const e = current.elements.find(e => e.id === id);
  document.querySelector('#details').textContent = e ? `${e.id} · ${e.type}\nPosition: ${e.x}, ${e.y}, ${e.z} mm\nSize: ${e.w} × ${e.d} × ${e.h} mm\nRotation: ${e.rot}°\nShape: ${e.shape ? e.shape.plane + ' profile' : 'box'}\nWorld bounds:\n${e.bounds.min.map(fmt).join(', ')} → ${e.bounds.max.map(fmt).join(', ')}` : '';
}

function geometry(e) {
  if (!e.shape) {
    const g = new THREE.BoxGeometry(e.w,e.d,e.h);
    g.translate(e.w/2,e.d/2,e.h/2);
    return g;
  }
  const shape = new THREE.Shape();
  e.shape.points.forEach(([u,v],i) => i ? shape.lineTo(u,v) : shape.moveTo(u,v));
  shape.closePath();
  const g = new THREE.ExtrudeGeometry(shape,{depth:e.shape.plane === 'plan' ? e.h : e.d,bevelEnabled:false,steps:1});
  if (e.shape.plane === 'elevation') {
    // Local extruded (u,v,t) -> booth (u,d-t,v), preserving handedness.
    g.rotateX(Math.PI/2);
    g.translate(0,e.d,0);
  }
  return g;
}

function fit(view) {
  activeView = view;
  const b = commonBounds;
  const center = b.getCenter(new THREE.Vector3());
  const size = b.getSize(new THREE.Vector3());
  const distance = Math.max(size.x,size.y,size.z,1)*1.8 / Math.min(camera.aspect,1);
  camera.near = Math.max(distance/10000,0.01); camera.far = distance*100;
  camera.up.set(0,0,1);
  if (view === 'top') {camera.up.set(0,1,0); camera.position.copy(center).add(new THREE.Vector3(0,0,distance));}
  else if (view === 'front') camera.position.copy(center).add(new THREE.Vector3(0,-distance,0));
  else camera.position.copy(center).add(new THREE.Vector3(distance*.7,-distance,distance*.65));
  controls.target.copy(center); camera.lookAt(center); camera.updateProjectionMatrix(); controls.update();
}

function load(index) {
  if (group) {
    scene.remove(group);
    group.traverse(o => { if(o.geometry) o.geometry.dispose(); if(o.material) o.material.dispose(); });
  }
  current=options[index]; group=new THREE.Group(); meshes=[]; scene.add(group);
  const tbody=document.querySelector('#elements'); tbody.replaceChildren();
  for(const e of current.elements) {
    const g=geometry(e);
    const mesh=new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:e.color,roughness:0.85,side:THREE.DoubleSide}));
    mesh.position.set(e.x,e.y,e.z); mesh.rotation.z=THREE.MathUtils.degToRad(e.rot); mesh.userData.id=e.id;
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(g),new THREE.LineBasicMaterial({color:0x263644})));
    group.add(mesh); meshes.push(mesh);
    const row=document.createElement('tr'); row.dataset.id=e.id;
    for(const text of [e.id+' · '+e.type,`${e.w} × ${e.d} × ${e.h}`]) {const td=document.createElement('td'); td.textContent=text; row.append(td);}
    row.addEventListener('click',()=>choose(e.id)); tbody.append(row);
  }
  const {width:w,depth:d,open_sides:sides}=current.footprint;
  const g=new THREE.BufferGeometry().setFromPoints([[0,0,0],[w,0,0],[w,d,0],[0,d,0]].map(p=>new THREE.Vector3(...p)));
  group.add(new THREE.LineLoop(g,new THREE.LineBasicMaterial({color:0x127689})));
  document.querySelector('#summary').textContent=`${current.label} · ${w} × ${d} mm footprint · maximum venue height ${current.venue.max_height} mm · open sides: ${sides.join(', ') || 'none'}. ${current.elements.length} elements.`;
  document.querySelector('#warnings').textContent=current.warnings.join('\n');
  choose(null); solids(); fit(activeView);
}

function solids() {const on=document.querySelector('#solid').checked; meshes.forEach(m=>{m.material.visible=on;});}

try {
  scene=new THREE.Scene(); scene.background=new THREE.Color(0xedf1f4);
  camera=new THREE.PerspectiveCamera(45,1,1,100000); camera.up.set(0,0,1);
  renderer=new THREE.WebGLRenderer({antialias:true}); renderer.setPixelRatio(Math.min(window.devicePixelRatio,2)); host.append(renderer.domElement);
  controls=new OrbitControls(camera,renderer.domElement); controls.enableDamping=true;
  scene.add(new THREE.HemisphereLight(0xffffff,0x697681,2));
  const light=new THREE.DirectionalLight(0xffffff,2.5); light.position.set(1000,-3000,6000); scene.add(light);
  options.forEach((o,i)=>{const item=document.createElement('option');item.value=i;item.textContent=o.label;selector.append(item);});
  selector.addEventListener('change',()=>load(Number(selector.value)));
  document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>fit(b.dataset.view)));
  document.querySelector('#solid').addEventListener('change',solids);
  let down;
  renderer.domElement.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY];});
  renderer.domElement.addEventListener('pointerup',e=>{
    if(!down || Math.hypot(e.clientX-down[0],e.clientY-down[1])>5) return;
    const r=renderer.domElement.getBoundingClientRect(); pointer.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);
    raycaster.setFromCamera(pointer,camera); const hit=raycaster.intersectObjects(meshes,false)[0]; choose(hit ? hit.object.userData.id : null);
  });
  const resize=()=>{const w=host.clientWidth,h=host.clientHeight; renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();};
  new ResizeObserver(resize).observe(host);resize();load(0);error.textContent='';
  renderer.setAnimationLoop(()=>{controls.update();renderer.render(scene,camera);});
} catch(e) {error.textContent='Preview failed: '+e.message; console.error(e);}

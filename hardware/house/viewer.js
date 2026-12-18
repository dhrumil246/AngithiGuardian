import * as T from "three";
import {OrbitControls} from "three/examples/jsm/controls/OrbitControls.js";
const view=document.querySelector('main'), renderer=new T.WebGLRenderer({antialias:true});
view.append(renderer.domElement);
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
const scene=new T.Scene(), camera=new T.PerspectiveCamera(34,1,1,2000);
scene.background=new T.Color(0xe7e7de);
const ctrl=new OrbitControls(camera,renderer.domElement);
ctrl.target.set(0,32,-14);ctrl.enablePan=false;ctrl.maxPolarAngle=Math.PI*.49;
ctrl.minDistance=160;ctrl.maxDistance=970;
function resize(){let {clientWidth:w,clientHeight:h}=view;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()}
function home(){camera.position.set(-192,525,316).multiplyScalar(Math.max(1,1.11/camera.aspect));ctrl.update()}
resize();home();window.addEventListener('resize',resize);
scene.add(new T.HemisphereLight(0xfffafa,0xd7c7af,2));
let light=new T.DirectionalLight(0xfff8e8,2.3);
light.position.set(-200,460,140);light.castShadow=true;
Object.assign(light.shadow.camera,{left:-250,right:250,top:250,bottom:-250,near:1,far:1100});
light.shadow.mapSize.set(2048,2048);light.shadow.bias=-.00025;scene.add(light);
function mesh(geometry,x,y,z,color,parent=scene){
 let m=new T.Mesh(geometry,new T.MeshStandardMaterial({color,roughness:.77}));
 m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m
}
function box(x,y,z,w,h,d,c,p){return mesh(new T.BoxGeometry(w,h,d),x,y,z,c,p)}
function cyl(x,y,z,r,h,c,p){return mesh(new T.CylinderGeometry(r,r,h,40),x,y,z,c,p)}
let ivory=0xf3dfbf,teal=0x146862,black=0x162b33,blue=0x195989,copper=0xd87b43;
box(0,-2,0,1200,4,1200,0xe7e7de);
for(const [i,r] of WALLS.entries()){
 const [x,y,z,X,Y,Z]=r; box((x+X)/2,(z+Z)/2,-(y+Y)/2,X-x,Z-z,Y-y,[3,8].includes(i)?teal:ivory);
}
box(-60,2,-81,42,4,26,copper);
box(-58,18.5,-86,23,29,12.2,blue);box(-58,24,-86,32,2,12.2,blue);
cyl(-52,33,-86,3,2,black);
const hinge=new T.Group();scene.add(hinge);hinge.position.set(-52,34,-86);
box(7,1,0,14,2,4,0xfff6e0,hinge);
cyl(0,1,0,2,2,0xb7b8ba,hinge);
box(35,25,0,70,46,2,0x148880,hinge);
for(let i=0;i<4;i++)box(35,11+i*9,1.1,57,1,.2,0x76c6ae,hinge);
box(-66,4,25,54,2,28,black);box(-60,6.5,25,22,3,16,0xb0b9b4);
box(-89,7,25,10,5,9,0x909998);box(-124,7,25,61,4,5,black);
for(let i=0;i<15;i++)for(let z of [13,37])cyl(-84+i*2.54,5.5,z,.75,1,0xedba55);
box(-75,4,-31,28,2,28,blue);box(-75,6,-31,26,2,17,0x091c27);
for(let i=0;i<3;i++)box(-77,7.1,-35+i*4,16-i*3,.3,1,i?0x7ce3f4:0xffc060);
box(-8,4,-11,34,2,23,blue);cyl(-3,13,-11,9,17,0x9fa7a7);cyl(-3,22,-11,7.8,1,0x495863);
for(let i=-5;i<=5;i++)box(-3+i,22.6,-11,.36,.2,2*Math.sqrt(54-i*i),0xbec6c7);
for(let x of [-60,-38]){
 box(x,3,1,20,.7,.7,0x898d92);box(x,3,1,9,3,3,0xeac499);
 for(let i of [-3,-1,2])box(x+i,3,1,.8,3.2,3.2,i===-1?black:copper)
}
function wire(points,c){
 let curve=new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)));
 mesh(new T.TubeGeometry(curve,36,.65,6,false),0,0,0,c)
}
for(let i=0;i<3;i++)wire([[-56+i*2,8,-79],[-42+i*2,20,-62],[-42+i*2,20,-15],[-52+i*2,6,13]],[copper,black,0xbd5143][i]);
for(let i=0;i<4;i++)wire([[-80+i*3,5,-43],[-98-i*2,18,-20],[-83+i*3,6,13]],[0xb84f40,black,teal,0xe8ad40][i]);
wire([[-24,5,-10],[-26,9,-5],[-28,3,1]],copper);
wire([[-49,3,1],[-58,10,6],[-63,6,13]],teal);
let cmd=0,angle=0,level=0,timer;
const title=document.querySelector('output'),read=document.querySelector('strong');
function select(n){
 clearTimeout(timer);level=n;
 if(n===2)cmd=90;
 if(n===0&&cmd)timer=setTimeout(()=>{cmd=0},3000);
 document.querySelectorAll('[data-level]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.level)===n));
}
document.querySelectorAll('[data-level]').forEach(b=>b.onclick=()=>select(+b.dataset.level));

document.querySelector('#detail').onclick=()=>{camera.position.set(-8,155,-290);ctrl.target.set(-23,49,-88);ctrl.update()};
document.querySelector('#fit').onclick=()=>{ctrl.target.set(0,32,-14);home()};
select(0);let last=0;
renderer.setAnimationLoop(t=>{
 let step=Math.min(t-last,60)*.105;last=t;
 angle+=Math.sign(cmd-angle)*Math.min(Math.abs(cmd-angle),step);
 hinge.rotation.y=angle*Math.PI/180;
 title.textContent=Math.round(angle)+'°';
 read.textContent=level===0&&cmd?'Cooling down':['Baseline','Watch','Act'][level];
 renderer.render(scene,camera);
});

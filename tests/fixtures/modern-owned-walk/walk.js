import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createOwnedMotionLibrary} from '../../../cantina-owned-motion-runtime.js';
import {prepareModernOwnedWalk} from '../../../modern-owned-walk.js';
import {OWNED_MOTION_MODELS} from '../../../cantina-owned-motion-catalogue.js';
const scene=new T.Scene(),camera=new T.PerspectiveCamera(42,2,.1,100),renderer=new T.WebGLRenderer();renderer.setSize(1200,600);document.body.append(renderer.domElement);camera.position.set(0,8,22);camera.lookAt(0,0,0);scene.add(new T.HemisphereLight(0xffffff,0x777777,3));
const library=createOwnedMotionLibrary({loader:new GLTFLoader()}),actors=[],pool=Object.entries(OWNED_MOTION_MODELS);
for(let i=0;i<8;i++){const [definition,modelKey]=pool[i%pool.length],entry={definition,modelKey,account:{allyCode:String(100000000+i),rosterConfirmed:true,ownedDefinitions:[definition]}},prepared=await prepareModernOwnedWalk({entry,prepareNativeMotion:e=>library.load(e),roomMatrix:new T.Matrix4().toArray()}),stand=new T.Group();stand.position.set((i%4-1.5)*3,0,Math.floor(i/4)*4);scene.add(stand);const bound=await prepared.mount(stand,i,0);actors.push({prepared,stand,bound});}
window.walkFixture={ready:true,advance(){for(const a of actors)a.bound.motion.play(a.bound.walkClip);for(let i=0;i<90;i++)for(const a of actors){a.stand.position.z-=.005;a.stand.updateMatrixWorld(true);a.bound.motion.sample(i/60);}renderer.render(scene,camera);return actors.map(a=>({clip:a.bound.motion.currentClip,disabled:a.bound.motion.disabled,position:a.stand.position.toArray(),scale:a.stand.scale.toArray()}));},idle(){for(const a of actors)a.bound.motion.play(a.bound.idleClip);for(let i=90;i<120;i++)for(const a of actors)a.bound.motion.sample(i/60);renderer.render(scene,camera);return actors.map(a=>a.bound.motion.motionState.active);},dispose(){for(const a of actors)a.prepared.release();library.dispose();renderer.dispose();}};
renderer.render(scene,camera);

const rooms=new WeakMap();
const same=(a,b)=>{for(let i=0;i<16;i++)if(!Object.is(a[i],b[i]))return false;return true;};

/** Camera/Unity arithmetic shared by the native material bridges. Hologram
 * values are borrowed until the next draw and its pinned factory copies them
 * synchronously. MatCap frames retain newly owned named arrays for callers.
 * There is no frame clock or transform-version assumption: compare the actual
 * matrix values, including in-place edits and signed zero, on every draw. */
export function createModernCantinaDrawContext({THREE:T,unity}){
 let versions=rooms.get(unity);if(!versions){versions=new WeakMap();rooms.set(unity,versions);}
 const existing=versions.get(T);if(existing)return existing;
 const unityInput=new T.Matrix4(),viewInput=new T.Matrix4(),projectionInput=new T.Matrix4();
 const inverse=new T.Matrix4(),world=new T.Matrix4(),worldInverse=new T.Matrix4(),view=new T.Matrix4(),projection=new T.Matrix4(),viewProjection=new T.Matrix4();
 const positionSample=new T.Vector3(),positionInput=new T.Vector3(),position=new T.Vector3();
 const borrowed={objectToWorld:world,worldToView:view,nativeProjection:projection,rasterProjection:null,cameraPosition:position};
 let initialized=false,positionKnown=false,viewProjectionCurrent=false;
 function sample(object,camera){
  const unityChanged=!initialized||!same(unityInput.elements,unity.matrixWorld.elements);
  const viewChanged=unityChanged||!same(viewInput.elements,camera.matrixWorldInverse.elements);
  const projectionChanged=!initialized||!same(projectionInput.elements,camera.projectionMatrix.elements);
  if(unityChanged){positionKnown=false;unityInput.copy(unity.matrixWorld);inverse.copy(unity.matrixWorld).invert();}
  if(viewChanged){viewInput.copy(camera.matrixWorldInverse);view.copy(camera.matrixWorldInverse).multiply(unity.matrixWorld);}
  if(projectionChanged){projectionInput.copy(camera.projectionMatrix);projection.copy(camera.projectionMatrix);const e=projection.elements;for(const i of [2,6,10,14])e[i]=.5*(e[i]+e[i+1]);}
  if(viewChanged||projectionChanged)viewProjectionCurrent=false;
  world.copy(inverse).multiply(object.matrixWorld);
  // getWorldPosition updates camera ancestors. Keep its original draw-time
  // side effect and sample view/projection before it, as both bridges did.
  const currentPosition=camera.getWorldPosition(positionSample);
  if(!positionKnown||!Object.is(positionInput.x,currentPosition.x)||!Object.is(positionInput.y,currentPosition.y)||!Object.is(positionInput.z,currentPosition.z)){
   positionInput.copy(currentPosition);position.copy(currentPosition).applyMatrix4(inverse);positionKnown=true;
  }
  borrowed.rasterProjection=camera.projectionMatrix;initialized=true;return borrowed;
 }
 const api={
  hologram:sample,
  matcap(object,camera,time,size){
   sample(object,camera);
   if(!size?.every(n=>Number.isFinite(n)&&n>0))throw Error('Actual drawing-buffer dimensions or explicit parent viewport required');
   worldInverse.copy(world).invert();
   if(!viewProjectionCurrent){viewProjection.copy(projection).multiply(view);viewProjectionCurrent=true;}
   return {output:'raw-Gamma-no-encoding',coordinates:'Unity-local-LH/column-major/D3D-clip01',named:{
    unity_ObjectToWorld:world.toArray(),unity_WorldToObject:worldInverse.toArray(),unity_MatrixV:view.toArray(),unity_MatrixVP:viewProjection.toArray(),glstate_matrix_projection:projection.toArray(),
    _WorldSpaceCameraPos:[...position.toArray(),1],_Time:[time/20,time,time*2,time*3],_ProjectionParams:[1,camera.near,camera.far,1/camera.far],_ScreenParams:[size[0],size[1],1+1/size[0],1+1/size[1]]}};
  }
 };
 versions.set(T,api);return api;
}

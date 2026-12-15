import {createHologramFactory, sha} from './assets/cantina-modern-hologram-shaders/factory.mjs';
import {createModernCantinaDrawContext} from './modern-cantina-draw-context.js';
import {installModernHologramUploadPolicy} from './modern-cantina-hologram-uploads.js';

/** Parent coordinate/texture bridge for the pinned original 687/821 programs.
 * The room contains one Unity→Three reflection; remove it only for native
 * shader inputs, then project that same view through the actual GL camera. */
export async function attachModernHolograms({room, THREE:T, resolveAsset, fetcher=fetch,
  textureFetcher=fetcher, signal, getFrame, sourceFactory=createHologramFactory, sourcePath='assets/cantina-modern-hologram-shaders/source.json'}={}) {
  const unity=room?.root?.children.find(node=>node.name==='unity-native-space');
  if(!unity || typeof getFrame!=='function')throw TypeError('Original Unity mounting frame and explicit physical render frame required');
  // The pinned factory copies this borrowed scratch synchronously. Injected
  // factories keep the original fresh-value ownership contract below.
  const nativeDrawContext=sourceFactory===createHologramFactory?createModernCantinaDrawContext({THREE:T,unity}):null;
  const read=async(path,loader=fetcher,loadSignal=signal)=>{loadSignal?.throwIfAborted();const r=await loader(resolveAsset(path),{signal:loadSignal});if(!r.ok)throw Error('Native hologram asset HTTP '+r.status);const b=await r.arrayBuffer();loadSignal?.throwIfAborted();return b;};
  const sourceBytes=await read(sourcePath);
  const shared=new Map(),owned=new Set(),before=new Map();let api,restoreUploads=()=>{};
  room.root.traverse(object=>{for(const material of [object.material].flat().filter(Boolean)){
    const values=[...Object.values(material),...Object.values(material.uniforms||{}).map(u=>u.value)];
    for(const value of values)if(value?.isTexture && value.userData.nativeTextureId)shared.set(value.userData.nativeTextureId,value);
  }if(object.isMesh)before.set(object,[object.material].flat());});
  try {
    api=await sourceFactory({THREE:T,sourceBytes,signal,outputContract:'source-raw-gamma',
      drawContext(object,camera){
        if(nativeDrawContext)return nativeDrawContext.hologram(object,camera);
        const inverse=unity.matrixWorld.clone().invert(),view=camera.matrixWorldInverse.clone().multiply(unity.matrixWorld);
        const nativeProjection=camera.projectionMatrix.clone(),e=nativeProjection.elements;
        // Original D3D clip Z is [0,w], GL clip Z is [-w,w]. XY/W stay identical.
        for(const i of [2,6,10,14])e[i]=.5*(e[i]+e[i+1]);
        return {objectToWorld:inverse.clone().multiply(object.matrixWorld),worldToView:view,nativeProjection,
          rasterProjection:camera.projectionMatrix,cameraPosition:camera.getWorldPosition(new T.Vector3()).applyMatrix4(inverse)};
      },
      async textureProvider(meta,{signal:loadingSignal}){
        loadingSignal?.throwIfAborted();const raw=await read('assets/cantina-modern/'+meta.path,textureFetcher,loadingSignal);
        if(await sha(raw)!==meta.pngSha256)throw Error('Native hologram texture fingerprint mismatch');
        loadingSignal?.throwIfAborted();let texture=shared.get(meta.id),image;
        if(!texture){
          image=await createImageBitmap(new Blob([raw],{type:'image/png'}),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'});
          if(loadingSignal?.aborted){image.close();loadingSignal.throwIfAborted();}
          texture=new T.Texture(image);const s=meta.metadata.m_TextureSettings;
          texture.flipY=false;texture.colorSpace=T.NoColorSpace;texture.generateMipmaps=false;
          texture.magFilter=texture.minFilter=s.m_FilterMode===0?T.NearestFilter:T.LinearFilter;
          texture.wrapS=s.m_WrapU===1?T.ClampToEdgeWrapping:T.RepeatWrapping;
          texture.wrapT=s.m_WrapV===1?T.ClampToEdgeWrapping:T.RepeatWrapping;
          texture.anisotropy=s.m_Aniso;texture.needsUpdate=true;owned.add(texture);
        }
        let released=false;return {texture,pngSha256:meta.pngSha256,release(){if(released)return;released=true;if(owned.delete(texture)){texture.dispose();image.close();}}};
      }});
    await api.attach(room.root);
    if(sourceFactory===createHologramFactory)restoreUploads=installModernHologramUploadPolicy({THREE:T,root:room.root,before,source:JSON.parse(new TextDecoder().decode(sourceBytes))});
    const update=time=>{const frame=getFrame();api.update({...frame,nativeTime:[time/20,time,2*time,3*time]});};
    update(0);
    return {update,setAccount:api.setAccount?.bind(api),setZoneState:api.setZoneState?.bind(api),diagnostics:()=>({...api.diagnostics(),ownedTextures:owned.size,
      clock:'parent elapsed, frozen while room inactive',projection:'GL camera XY/W, D3D Z remap',
      nativeFinalTargetVerified:false}),dispose:()=>{restoreUploads();return api.dispose();}};
  }catch(error){restoreUploads();await api?.dispose();for(const t of owned){t.dispose();t.image?.close();}owned.clear();throw error;}
}

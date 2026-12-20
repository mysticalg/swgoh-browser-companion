import * as T from 'three';

// Render the room just once. The lens uses that frame's hardware depth for
// the focus pull. DOM captions, controls and the score stay sharp.
export function createBattleLens(renderer){
 const size=new T.Vector2(),target=new T.WebGLRenderTarget(1,1,{
  depthTexture:new T.DepthTexture(1,1,T.UnsignedIntType),depthBuffer:true,
  minFilter:T.LinearFilter,magFilter:T.LinearFilter
 });
 const uniforms={
  image:{value:target.texture},depthMap:{value:target.depthTexture},
  planes:{value:new T.Vector2()},focus:{value:1},aperture:{value:1},aspect:{value:1}
 };
 const material=new T.ShaderMaterial({
  uniforms,depthTest:false,depthWrite:false,toneMapped:false,
  vertexShader:`
   varying vec2 vUv;
   void main(){vUv=uv;gl_Position=vec4(position.xy,0.0,1.0);}
  `,
  fragmentShader:`
   uniform sampler2D image,depthMap;
   uniform vec2 planes;
   uniform float focus,aperture,aspect;
   varying vec2 vUv;
   float distanceAt(vec2 uv){
    float z=texture2D(depthMap,uv).r;
    return planes.x*planes.y/(planes.y-z*(planes.y-planes.x));
   }
   void main(){
    float z=distanceAt(vUv);
    float blur=smoothstep(.045,.61,abs(1.-focus/z))*aperture;
    vec3 color=texture2D(image,vUv).rgb;
    if(blur>.03){
     vec3 sum=color;
     float weight=1.;
     vec2 angle=vec2(1.,0.);
     vec2 radius=vec2(1./aspect,1.)*.0068*blur;
     for(int i=0;i<16;i++){
      float r=sqrt((float(i)+.5)/16.);
      vec2 uv=vUv+radius*angle*r;
      float sampleDepth=distanceAt(uv);
      // Avoid carrying an in-focus silhouette across a blurred background.
      float w=.04+.96*smoothstep(.005,.16,abs(1.-focus/sampleDepth));
      sum+=texture2D(image,uv).rgb*w;
      weight+=w;
      angle=mat2(-.737369,.67549,-.67549,-.737369)*angle;
     }
     color=sum/weight;
    }
    vec2 edge=vUv-.5;
    color*=1.-.21*smoothstep(.08,.5,dot(edge,edge));
    gl_FragColor=vec4(color,1.);
    #include <colorspace_fragment>
   }
  `
 });
 const quad=new T.Mesh(new T.PlaneGeometry(2,2),material),screen=new T.Scene(),ortho=new T.OrthographicCamera(-1,1,1,-1,0,1);
 quad.frustumCulled=false;screen.add(quad);
 return {
  render(scene,{camera,focus,strength}){
   renderer.getDrawingBufferSize(size);
   const ratio=Math.min(1,2560/size.x,1440/size.y);
   target.setSize(Math.max(1,Math.round(size.x*ratio)),Math.max(1,Math.round(size.y*ratio)));
   uniforms.planes.value.set(camera.near,camera.far);
   uniforms.focus.value=focus;uniforms.aperture.value=strength;uniforms.aspect.value=camera.aspect;
   const prior=renderer.getRenderTarget();
   try{renderer.setRenderTarget(target);renderer.render(scene,camera);}
   finally{renderer.setRenderTarget(prior);}
   renderer.render(screen,ortho);
  },
  dispose(){target.dispose();quad.geometry.dispose();material.dispose();}
 };
}

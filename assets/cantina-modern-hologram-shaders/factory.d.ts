export interface TextureLease {texture:unknown;pngSha256:string;release():void}
export interface OriginalDrawContext {
 /** Original Unity object/world and source camera, BEFORE parent stage reflection. */
 objectToWorld:unknown;worldToView:unknown;nativeProjection:unknown;
 /** Parent GL projection from that exact Unity-view coordinate frame. */
 rasterProjection:unknown;cameraPosition:unknown;
}
export interface HologramFactory {
 attach(root:unknown):Promise<{count:number;release():void}>;
 update(frame:{nativeTime:[number,number,number,number];width:number;height:number;projectionSign:1|-1}):void;
 diagnostics():{admittedBindings:number;sourceBindings:number;materials:number;textures:number;disposed:boolean};
 /** Detaches synchronously, await for pending/shared texture leases to settle. */
 dispose():Promise<unknown>;
}
export function createHologramFactory(options:{THREE:unknown;sourceBytes:ArrayBuffer|Uint8Array;textureProvider(meta:unknown,input:{signal?:AbortSignal}):Promise<TextureLease>;drawContext(object:unknown,camera:unknown):OriginalDrawContext;outputContract:'source-raw-gamma';signal?:AbortSignal}):Promise<HologramFactory>;
export const SOURCE_SHA256:string;
export function sha(bytes:ArrayBuffer|ArrayBufferView):Promise<string>;

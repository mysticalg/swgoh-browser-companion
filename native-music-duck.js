/** Keep the user's music volume while a finite foreground victory sting plays. */
export function createNativeMusicDucker(){
 const owners=new Set(),layers=new Set();
 const sync=()=>{for(const layer of layers)layer.setDucked(owners.size>0);};
 return Object.freeze({
  set(owner,active){if(typeof owner!=='string'||!owner||owner.length>160)throw TypeError('Music owner required');active?owners.add(owner):owners.delete(owner);sync();},
  add(layer){layers.add(layer);layer.setDucked(owners.size>0);return()=>{layers.delete(layer);layer.setDucked(false);};},
  get active(){return owners.size>0;}
 });
}
export const nativeMusicDucker=createNativeMusicDucker();

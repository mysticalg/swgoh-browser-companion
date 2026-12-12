/** Restore only an exact native mesh -> same-named native transform binding.
 * The static exporter baked prop vertices at the actor root. attach() preserves
 * that rest placement and lets the original wrist hierarchy carry the cup.
 */
export function attachNativeCups(root,parser=null){
 const names=['home_cantina_cup_mesh','home_cantina_cup_mesh (1)'];let attached=0;
 for(const name of names){
  const bones=[],meshes=[];
  root.traverse(node=>{
   const index=parser?.associations.get(node)?.nodes,sourceName=index===undefined?node.name:parser.json.nodes[index]?.name;
   if(node.userData.nativeBoneName===name&&!node.isMesh)bones.push(node);
   // GLTFLoader makes duplicate node names unique. Use its original node
   // association rather than guessing a suffix or attaching the wrong mesh.
   if(node.isMesh&&sourceName===name)meshes.push(node);
  });
  if(bones.length!==1||meshes.length!==1)continue;
  const bone=bones[0],mesh=meshes[0];let wrist=bone.parent;
  while(wrist&&!/^Right_(wrst|wpn|wpn_offset)JNT$/.test(wrist.userData.nativeBoneName||''))wrist=wrist.parent;
  if(!wrist)continue;
  root.updateMatrixWorld(true);bone.attach(mesh);mesh.matrixAutoUpdate=false;attached++;
 }
 return attached;
}

export function nativePatronActions(data,{cups=0,drink=null}={}){
 const alternates=(data.alternates||[]).filter(clip=>!clip.name.includes('takedrink'));
 // No invented stand-in prop: seated clip + original cup binding are required.
 if(cups>0&&drink?.name==='hmn_barpatron_sitting_takedrink'&&data.name==='hmn_barpatron_sitting_idle')alternates.unshift(drink);
 return {...data,alternates};
}

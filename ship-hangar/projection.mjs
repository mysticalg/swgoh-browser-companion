// Pure parent-fed collection projection. No account access, history or storage.
const fail=reason=>({schema:'owned-ship-projection/v1',ready:false,reason,ships:[],uniqueShips:0,ownerships:0});
export function projectOwnedShips({catalogue,definitions,accounts,scope}={}){
 if(!catalogue?.models||definitions?.verified!==true||!definitions.sourceSha256||!definitions.byId)return fail('verified-native-unitdef-projection-required');
 if(!Array.isArray(accounts)||!scope||!['account','selected','all'].includes(scope.mode))return fail('explicit-account-scope-required');
 const byAccount=new Map(accounts.map(a=>[a.accountId,a]));if(byAccount.size!==accounts.length)return fail('duplicate-account-sample');
 const selected=scope.mode==='all'?[...byAccount.keys()]:scope.mode==='account'?[scope.accountId]:scope.accountIds;
 if(!Array.isArray(selected)||new Set(selected).size!==selected.length||selected.some(id=>typeof id!=='string'||!byAccount.has(id)))return fail('missing-or-ambiguous-account-scope');
 const ships=new Map(),ignored=[];let ownerships=0;
 for(const id of selected){const a=byAccount.get(id);if(a.confirmed!==true||a.complete!==true||a.partial||!a.revision||!a.sourceGeneration||!Array.isArray(a.units))return fail('incomplete-confirmed-account-projection');const seen=new Set();
  for(const row of a.units){if(typeof row?.definition!=='string')return fail('ambiguous-inventory-row');const base=row.definition.split(':')[0],def=definitions.byId[base];if(!def||def.id!==base)return fail('unknown-unit-definition');if(def.type!==2){ignored.push({definition:base,reason:'not-ship'});continue;}
   if(row.locked===true||row.stars===0)continue;
   if(row.locked!==false||!Number.isInteger(row.stars)||row.stars<1||row.stars>7||typeof row.instanceId!=='string'||!row.instanceId||seen.has(base))return fail('ambiguous-owned-ship-instance');seen.add(base);ownerships++;
   let ship=ships.get(base);if(!ship){const model=catalogue.models[def.unitPrefab],unsupported=model?.materialShaders.some(s=>!['Custom/MatCap/Master Lit Ship','Custom/Unlit/Texture (Additive)'].includes(s));ship={definition:base,name:def.name||base,prefab:def.unitPrefab||null,modelKey:model?.key??null,modelSha256:model?.sha256??null,available:!!model&&!unsupported,reason:!model?'native-prefab-binding-or-model-unavailable':unsupported?'unsupported-original-body-shader':null,capital:(def.categories||[]).includes('role_capital'),crew:[...(def.crew||[])],owners:[]};ships.set(base,ship);}
   if(ship.prefab!==def.unitPrefab)return fail('definition-prefab-drift');ship.owners.push({accountId:id,instanceId:row.instanceId,stars:row.stars,revision:a.revision,sourceGeneration:a.sourceGeneration});
  }
 }
 return {schema:'owned-ship-projection/v1',ready:true,sourceConfirmed:true,definitionSourceSha256:definitions.sourceSha256,selectedAccounts:[...selected].sort(),ships:[...ships.values()].sort((a,b)=>a.definition.localeCompare(b.definition)),uniqueShips:ships.size,ownerships,ignored};
}

/** Deterministic size-aware display layout. No per-hull rescale or fleet cap.
 * Parent may inject an exact safe bay reservation predicate. Overflow goes to
 * an explicit separate outer preview rather than silently losing ownership. */
export function layoutOwnedShips(projection,catalogue,{bay={minX:-11,maxX:11,minZ:-12,maxZ:10,floorY:0},accept=()=>true,clearance=.35,margin=.6}={}){
 if(!projection.ready)throw Error('Confirmed projection required');const placements=[],occupied=[];let outerX=catalogue.room.bounds.max[0]+20;
 const overlap=(a,b)=>a.minX<b.maxX&&a.maxX>b.minX&&a.minZ<b.maxZ&&a.maxZ>b.minZ;
 for(const ship of projection.ships){if(!ship.available)continue;const m=catalogue.models[ship.prefab],b=m.bounds,w=b.max[0]-b.min[0],d=b.max[2]-b.min[2],h=b.max[1]-b.min[1];let found=null;
  if(!ship.capital&&w+margin*2<bay.maxX-bay.minX&&d+margin*2<bay.maxZ-bay.minZ){for(let z=bay.maxZ-d/2-margin;z>=bay.minZ+d/2+margin&&!found;z-=.5)for(let x=bay.minX+w/2+margin;x<=bay.maxX-w/2-margin;x+=.5){const rect={minX:x-w/2-margin,maxX:x+w/2+margin,minZ:z-d/2-margin,maxZ:z+d/2+margin};if(occupied.some(o=>overlap(o,rect)))continue;const position=[x-(b.min[0]+b.max[0])/2,bay.floorY+clearance-b.min[1],z-(b.min[2]+b.max[2])/2];if(accept({ship,model:m,position,rect,height:h,clearance})){found={definition:ship.definition,prefab:ship.prefab,zone:'hangar',position,scale:1,bounds:b,authorship:'APP size-aware suspended reference-pose exhibition; not native landing/contact'};occupied.push(rect);break;}}}
  if(!found){const position=[outerX-b.min[0],clearance-b.min[1],0];found={definition:ship.definition,prefab:ship.prefab,zone:'outer-preview',position,scale:1,bounds:b,reason:ship.capital?'capital-separate-berth':'no-safe-bay-fit',authorship:'APP separate outer berth; native dimensions unchanged'};outerX+=w+Math.max(10,w*.2);}
  placements.push(found);
 }
 return {placements,bay,sourceUnitScale:1,policy:'No canonical metre claim or model normalization; separate capital/overflow preview, no arbitrary 8/20 ship cap'};
}

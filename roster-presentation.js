export function rosterFrame(unit){
 if(unit.type!==1)return null;
 const tier=Math.max(1,Math.min(13,Number(unit.gear)||1));
 return tier===13?`TierHighlight13_${unit.alignment===2?'light':unit.alignment===3?'dark':'neutral'}`:`TierHighlight${tier}`;
}
export function rosterRelicBadge(unit){
 if(unit.type!==1||!(unit.relic>0))return null;
 return `icon_relic_badge${unit.alignment===2?'_LS':unit.alignment===3?'_DS':''}`;
}

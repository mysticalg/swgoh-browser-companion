const MODELS=new Set(['anakin','ahsoka','ventress','droideka']);
export function nativePortraitUrl(value){
  if(typeof value!=='string'||!/^\/assets\/roster\/[A-Za-z0-9_.-]+\.webp$/.test(value))return null;
  const name=value.slice('/assets/roster/'.length);
  return new URL(`../assets/roster/${name}`,import.meta.url).href;
}
export function validateNativeRosterData(input) {
  const data=structuredClone(input);
  if(data?.schema!==1 || typeof data.version!=='string' || !data.units || Array.isArray(data.units)
      || Object.keys(data.units).length<1 || Object.keys(data.units).length>512 || !data.missions)throw Error('Unsupported local native roster metadata');
  for(const [base,u] of Object.entries(data.units)){
    if(base!==u.baseId || !/^[A-Z0-9_]+$/.test(base) || u.combatType!==1 || !Array.isArray(u.categories)
      || !['light','dark','neutral','unknown'].includes(u.alignment) || (u.modelKind!=null && !MODELS.has(u.modelKind))
      || (u.portrait!=null && !/^\/assets\/roster\/[A-Za-z0-9_.-]+\.webp$/.test(u.portrait)))throw Error('Invalid native character metadata identity');
  }
  return data;
}
export async function loadNativeRosterData({signal}={}) {
  const response=await fetch(new URL('../assets/manual-battle/roster-native.json',import.meta.url),{signal});
  if(!response.ok)throw Error(`Native roster metadata unavailable (${response.status})`);
  const text=await response.text();if(text.length>8*1024*1024)throw Error('Native roster metadata exceeds bound');
  return validateNativeRosterData(JSON.parse(text));
}

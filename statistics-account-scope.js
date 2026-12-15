import {normalizeStatisticsCode} from './statistics-model.js';

/** Scope views without removing archived rows or changing account identities. */
export function statisticsAccountScope(selected, savedCodes=[]){
 const saved=new Set(savedCodes.map(normalizeStatisticsCode).filter(Boolean));
 if(selected==='recorded'||selected==='all'&&!saved.size)return ()=>true;
 if(selected==='all')return code=>saved.has(normalizeStatisticsCode(code));
 const wanted=normalizeStatisticsCode(selected);
 return code=>normalizeStatisticsCode(code)===wanted;
}

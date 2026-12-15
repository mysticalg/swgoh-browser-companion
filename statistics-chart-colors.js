// Paired colors keep each saved account distinct on the two-series energy chart.
// All colors have at least 4.5:1 contrast against the chart's dark background.
export const STATISTICS_CHART_COLORS=Object.freeze([
 '#62d7ff','#ffad66','#8ce99a','#d6a3ff',
 '#f7d864','#ff80b5','#a3b5ff','#66e0c5',
 '#ff9d9d','#c5ec6b','#d2c0ff','#66c7ff',
 '#e8df9b','#f4a1df','#a6e5c1','#ffb88b',
]);
const code=value=>String(value||'').replace(/\D/g,'');
const uniqueCodes=values=>[...new Set(values.map(code).filter(Boolean))].sort();

/** Resolve from the full account scope, never a filtered chart or display name. */
export function createStatisticsChartColors(savedCodes=[],historyCodes=[]){
 const saved=uniqueCodes(savedCodes),savedSet=new Set(saved);
 const scope=[...saved,...uniqueCodes(historyCodes).filter(value=>!savedSet.has(value))];
 const slots=new Map(scope.map((value,index)=>[value,index]));
 return (accountCode,metric)=>{
  const index=slots.get(code(accountCode))??0,variant=metric==='energySpent'?1:0;
  const paletteIndex=index*2+variant;
  if(paletteIndex<STATISTICS_CHART_COLORS.length)return STATISTICS_CHART_COLORS[paletteIndex];
  // Older archived accounts can exceed the eight saved-account palette slots.
  return `hsl(${(index*137.508+variant*67.5)%360} 80% 73%)`;
 };
}

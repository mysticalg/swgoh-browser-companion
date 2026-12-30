// Compact balance rows may predate the richer saved-account view. Preserve
// known regeneration metadata while taking balances from the newer row.
export function mergeEnergyDisplay(previous=[],current=[]){
 const metadata=new Map(previous.map(row=>[Number(row.type),row]));
 return current.map(row=>({...metadata.get(Number(row.type)),...row}));
}

export function energyRefillLabel(quotes,kind,format=String){
 const quote=quotes?.[kind];
 if(quote)return `Refill · ${format(quote.price)} crystals`;
 return quotes&&Object.hasOwn(quotes,String(kind))?'No refill offer returned':'Refresh to load refill price';
}

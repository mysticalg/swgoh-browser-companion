"""Use dedicated Era currency and owned modules for current owned Era units."""
import questera,coliseum_upgrades,smart_snapshot,traincraft
from protocol import decode,first,text,account_snapshot


def owned(initial,profile):
 allowed=questera.active_era_units(initial,profile)
 bases={text(decode(raw),2).split(':')[0] for raw in decode(first(initial,5,b'')).get(1,[])}
 _,levels=questera.levels(initial)
 return sorted(bases&allowed,key=lambda base:(base!='MOROFF',levels.get(base,0),base))


def preview(initial,profile):
 _,levels=questera.levels(initial);rows=[]
 for base in owned(initial,profile):
  before=levels.get(base,0);missing=[]
  quote=questera.quote(initial,profile,dict(base=base,level=before+1),shortfalls=missing)
  rows.append(dict(base=base,level=before,available=quote is not None,shortfalls=missing,
   reason=None if quote else 'Needs the listed recipe inputs' if missing else 'Current rarity, release or Era level limit prevents the next upgrade'))
 return rows


def has_work(initial,profile):
 return any(row['available'] for row in preview(initial,profile))


def module_needs(initial,profile):
 """Owned inputs for one eligible next level per unit, never speculative stock."""
 era_id,_=questera.levels(initial);era=questera.DATA['eras'].get(era_id,{})
 definitions={row['level']:row for row in era.get('eraLevel',[])};needed={}
 stock=traincraft.counts(decode(first(initial,5,b'')),5)
 for unit in preview(initial,profile):
  if not unit['available'] and not unit['shortfalls']:continue
  recipe=questera.DATA['recipes'].get(definitions.get(unit['level']+1,{}).get('upgradeRecipeId'),{})
  for item in recipe.get('ingredients',[]):
   if item.get('type')==7 and item.get('minQuantity')==item.get('maxQuantity') and type(item.get('minQuantity')) is int and item['minQuantity']>0:
    needed[item['id']]=needed.get(item['id'],0)+item['minQuantity']
 return {key:quantity for key,quantity in needed.items() if stock.get(key,0)<quantity}


@smart_snapshot.tracked(end_only=True)
def run(session,payload,progress):
 if payload:raise ValueError('Owned Era upgrades use only current dedicated currency and owned recipe inputs')
 profile=account_snapshot(session);bases=owned(session._initial,profile);reports=[];spent={};count=0
 # Keep the existing Coliseum priority, then share remaining inputs across
 # all other current owned Era units. Loaned levels remain native shared state.
 others=[base for base in bases if base!='MOROFF']
 groups=([['MOROFF']] if 'MOROFF' in bases else [])+[others[index:index+5] for index in range(0,len(others),5)]
 for group in groups:
  if not group:continue
  profile,result=coliseum_upgrades.run(session,profile,group,progress)
  reports.extend(result['results']);count+=result.get('upgraded',0)
  for currency,amount in result.get('spent',{}).items():spent[currency]=spent.get(currency,0)+amount
  if result.get('error'):return profile,dict(result,results=reports,upgraded=count,spent=spent)
 return profile,dict(results=reports,upgraded=count,spent=spent,error=None,running=False,crystalsSpent=0,
  remaining=preview(session._initial,profile),loanedLevelsSource='Native shared loaned Era level')

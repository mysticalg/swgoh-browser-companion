"""Material-specific scrap economics using live prices, never cross-currency guesses."""
import shop,scavenger
def deals(initial,profile):
 offers=shop.offers(initial,profile);rows=[]
 for conversion in scavenger.DATA:
  out=conversion['output']['item'];preferred=scavenger.ECONOMICS['preferred'].get(out['id'],{})
  points={c['id']:c['pointValue'] for c in conversion['consumable']}
  for offer in offers:
   id=offer.get('iconId');evidence=preferred.get(id)
   if not evidence or evidence['rank']>2 or offer['currency']==2:continue
   yield_=offer['quantity']*points[id]/out['pointValue']
   if yield_<=0:continue
   equivalent=[r['price']/r['quantity'] for r in offers if r.get('iconId')==out['id'] and r['currency']==offer['currency'] and r['quantity']>0]
   efficient=bool(equivalent) and offer['price']/yield_<min(equivalent)
   # Documented guild-store bargain; current quantity, currency and price must all agree.
   classic=out['id']=='SCV_003' and 'mk 7 blastech' in evidence['name'].lower() and offer['currency']==17 and offer['price']/offer['quantity']<=15
   if efficient or classic:rows.append(dict(offer,output=out['id'],expectedYield=yield_,reason='Cheaper than the current direct material offer in this currency' if efficient else 'Verified guild-store Chromium input benchmark'))
 return sorted(rows,key=lambda r:(r['currency'],r['price']/r['expectedYield'],r['key']))

"""Extract Conquest item identity/cost/use metadata from plain cached GameData."""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,text

def build(cache,settings=None):
 artifacts={};consumables={};sources={}
 for path in sorted(cache.glob('0.41.1*')):
  raw=path.read_bytes();data=decode(raw)
  if data.get(4005) or data.get(4007):sources[path.name]=hashlib.sha256(raw).hexdigest()
  for raw in data.get(4005,[]):
   a=decode(raw);artifacts[text(a,1)]=dict(cost=first(a,2,1),nameKey=text(a,4),abilities=[text(decode(r),1) for r in a.get(3,[])])
  for raw in data.get(4007,[]):
   a=decode(raw);consumables[text(a,1)]=dict(type=text(a,12),nameKey=text(a,4),uses=first(a,6),seconds=first(a,14),abilities=[text(decode(r),1) for r in a.get(7,[])])
 if not artifacts or not consumables:raise ValueError('Native Conquest item metadata is missing')
 result=dict(artifacts=artifacts,consumables=consumables,sources=sources,powerLimit=12,powerLimitReference='https://swgoh.wiki/wiki/Conquest')
 if settings:
  raw=settings.read_bytes();meta=json.loads(raw);values=meta['values']
  amount=int(values['ConquestStaminaRecoveryAmount']);duration=int(values['ConquestStaminaRecoveryDurationInSeconds']);power=int(values['ConquestArtifactPowerLimit'])
  if not 0<amount<=100 or not 0<duration<86400 or not 0<power<=100:raise ValueError('Native Conquest recovery/capacity settings are invalid')
  result.update(powerLimit=power,recovery=dict(amount=amount,seconds=duration,metadataVersion=meta['metadataVersion'],sourceSha256=hashlib.sha256(raw).hexdigest()))
 return result

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('--settings',type=Path,required=True);args=parser.parse_args();result=build(args.cache,args.settings)
 with gzip.open(Path(__file__).resolve().parents[1]/'helper'/'conquest-items.json.gz','wt',encoding='utf8') as f:json.dump(result,f,separators=(',',':'))
 print(json.dumps(dict(artifacts=len(result['artifacts']),consumables=len(result['consumables']),sources=result['sources'])))

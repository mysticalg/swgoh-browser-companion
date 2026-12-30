"""Merge a new Conquest volume from the official game's plain GameData cache.

Only Conquest files are written; existing combat catalogues stay pinned. Unknown
entry/claim fields fail extraction rather than silently dropping a restriction.
"""
import argparse,gzip,hashlib,json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,text

def camel(name):
 a,*rest=name.split('_');return a+''.join(v[:1].upper()+v[1:] for v in rest)

class Native:
 def __init__(self,root):self.root=root;self.sources={}
 def message(self,kind,raw):
  source=(self.root/(kind+'.cs')).read_bytes();self.sources[kind]=hashlib.sha256(source).hexdigest();source=source.decode('utf8')
  fields={int(tag):(camel(key),typ,fmt) for tag,key,fmt,typ in re.findall(r'\[ProtoMember\((\d+),[^\n]*Name = "([^"]+)"[^\n]*DataFormat = DataFormat::(\w+)[^\n]*\)\]\s*public (List<\w+>|\w+)\s+\w+',source)}
  wire=decode(raw);unknown=set(wire)-set(fields)
  if unknown:raise ValueError(f'Unknown {kind} fields: {sorted(unknown)}')
  result={}
  for tag,values in wire.items():
   name,typ,fmt=fields[tag];many=typ.startswith('List<');typ=typ[5:-1] if many else typ
   typ={'String':'string','Int32':'int','Int64':'long','UInt32':'uint','UInt64':'ulong','Boolean':'bool'}.get(typ,typ)
   def convert(value):
    if typ=='string':return value.decode('utf8')
    if typ=='bool':return bool(value)
    if typ in ('int','long','uint','ulong'):
     return (value>>1)^-(value&1) if fmt=='ZigZag' else value-(1<<64) if typ in ('int','long') and value>=1<<63 else value
    declaration=(self.root/(typ+'.cs')).read_text(encoding='utf8')
    if 'public enum ' in declaration:return value
    return self.message(typ,value)
   converted=[convert(v) for v in values];result[name]=converted if many else converted[0]
  return result

def load(path):
 with gzip.open(path,'rt',encoding='utf8') as f:return json.load(f)

def write(path,value):
 temporary=path.with_suffix('.tmp')
 with gzip.open(temporary,'wt',encoding='utf8') as f:json.dump(value,f,separators=(',',':'))
 temporary.replace(path)

def build(cache,protos,volume,out):
 native=Native(protos);data=load(out/'conquest-catalogue.json.gz');feats=load(out/'conquest-feats.json.gz')
 definitions={};missions={};challenges={};sources={}
 for path in sorted(cache.glob('0.41.1*')):
  raw=path.read_bytes();wire=decode(raw)
  if any(tag in wire for tag in (4002,4003,13)):sources[path.name]=hashlib.sha256(raw).hexdigest()
  for r in wire.get(4002,[]):definitions[text(decode(r),1)]=decode(r)
  for r in wire.get(4003,[]):missions[text(decode(r),1)]=decode(r)
  for r in wire.get(13,[]):challenges[text(decode(r),1)]=decode(r)
 if volume not in definitions:raise ValueError('Volume absent from native cache: '+volume)
 definition=definitions[volume];diffs={};required=set()
 for raw in definition.get(5,[]):
  d=decode(raw);sectors=[]
  for raw in d.get(4,[]):
   s=decode(raw);nodes=[]
   for raw in s.get(2,[]):
    n=decode(raw);mission=text(n,3)
    if mission:required.add(mission)
    nodes.append(dict(id=text(n,1),type=first(n,2,1),conquestMissionId=mission,nameKey=text(n,5),conquestCompletionNode=bool(first(n,7)),unlockRequirementId=text(n,8),style=first(n,9,1),finishSector=bool(first(n,10))))
   sectors.append(dict(id=text(s,1),name=text(s,5),prefab=text(s,3),nodes=nodes))
  diffs[str(first(d,6))]=dict(minGp=first(d,2),recommendedGp=first(d,9),name=text(d,5),sectors=sectors,rewards=[native.message('RankRewardPreview',r) for r in d.get(8,[])],rankRewards=[native.message('RankRewardPreview',r) for r in d.get(7,[])])
 paths=load(out/'conquest-paths.json.gz')
 if any(s['prefab'] not in paths for d in diffs.values() for s in d['sectors']):raise ValueError('Native map connections are missing')
 for id in sorted(required):
  m=missions[id];battle=decode(first(m,2,b''))
  rules=native.message('EntryCategoryAllowed',first(battle,2,b''))
  data['missions'][id]=dict(cost=[native.message('BucketItem',r) for r in m.get(4,[])],battle=dict(combatType=first(battle,10,1),entryCategoryAllowed=rules))
 count=0
 locales=list((cache.parent/'Localization').rglob('Loc_ENG_US.txt'))
 labels=dict(line.split('|',1) for line in max(locales,key=lambda p:p.stat().st_mtime).read_text(encoding='utf8').splitlines() if '|' in line) if locales else {}
 for id,c in challenges.items():
  if not id.startswith(volume+'_'):continue
  meta=dict(id=id,nameKey=text(c,3),descKey=text(c,4),claimType=first(c,11,1),claimDisabled=bool(first(c,29)),reward=[native.message('BucketItem',r) for r in c.get(7,[])])
  meta.update(name=labels.get(meta['nameKey'],''),description=labels.get(meta['descKey'],''))
  if 27 in c:meta['claimRequirement']=native.message('Requirement',first(c,27))
  feats[id]=meta;count+=1
 if not count:raise ValueError('No current-volume feats found')
 for id,d in diffs.items():
  difficulty={8:'I_DIFF',9:'II_DIFF',10:'III_DIFF'}[int(id)]
  d['featIds']=sorted(k for k in feats if k.startswith(volume+'_') and ('_'+difficulty+'_') in k+'_' and any(r.get('type')==22 for r in feats[k].get('reward',[])))
 data['definitions'][volume]=dict(name=text(definition,2),difficulties=diffs)
 write(out/'conquest-catalogue.json.gz',data);write(out/'conquest-feats.json.gz',feats)
 evidence=dict(volume=volume,missions=len(required),feats=count,difficulties=list(diffs),gameDataSha256=sources,declarationSha256=native.sources)
 (out/'conquest-catalogue-source.json').write_text(json.dumps(evidence,indent=2),encoding='utf8')
 return evidence

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('protos',type=Path);parser.add_argument('volume');parser.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]/'helper');args=parser.parse_args()
 print(json.dumps(build(args.cache,args.protos,args.volume,args.out),indent=2))

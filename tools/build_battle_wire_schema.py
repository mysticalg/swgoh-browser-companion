"""Extract battle message wire fields from the recovered native declarations."""
import argparse,gzip,hashlib,json,re
from pathlib import Path

def build(root):
 messages={};enums={};hashes={};pending=['BattleFinishRequest']
 primitives={'int','long','uint','ulong','bool','float','double','string'}
 while pending:
  name=pending.pop()
  if name in messages or name in enums or name in primitives:continue
  raw=(root/(name+'.cs')).read_bytes();source=raw.decode('utf8');hashes[name]=hashlib.sha256(raw).hexdigest()
  if 'public enum ' in source:
   enums[name]=[int(v) for v in re.findall(r'^\s*\w+\s*=\s*(-?\d+)',source,re.M)];continue
  fields=[]
  for match in re.finditer(r'\[ProtoMember\((\d+),[^\n]*Name = "([^"]+)"[^\n]*\)\]\s*public (List<\w+>|\w+)\s+\w+',source):
   tag,key,kind=match.groups();repeated=kind.startswith('List<');kind=kind[5:-1] if repeated else kind
   kind={'String':'string','Int32':'int','Int64':'long','UInt32':'uint','UInt64':'ulong','Boolean':'bool','Single':'float','Double':'double'}.get(kind,kind)
   fields.append(dict(tag=int(tag),name=key,type=kind,repeated=repeated));pending.append(kind)
  if not fields:raise ValueError('No supported native fields: '+name)
  messages[name]=fields
 return dict(build='0.41.1',sources=hashes,messages=messages,enums=enums)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('root',type=Path);args=parser.parse_args()
 with gzip.open(Path(__file__).resolve().parents[1]/'helper'/'battle-wire-schema.json.gz','wt',encoding='utf8') as f:json.dump(build(args.root),f,separators=(',',':'))

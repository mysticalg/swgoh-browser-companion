"""Decode public GameData with recovered protobuf declarations and defaults."""
import re,struct,sys
from pathlib import Path
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode

PATTERN=re.compile(r'(?:\[DefaultValue\(([^\n]+)\)\]\s*)?\[ProtoMember\((\d+),[^\n]*Name = "([^"]+)"[^\n]*DataFormat = DataFormat::(\w+)[^\n]*\)\]\s*public (List<\w+>|\w+)\s+\w+')
ALIASES={'String':'string','Boolean':'bool','Int32':'int','Int64':'long','UInt32':'uint','UInt64':'ulong','Single':'float'}
def camel(value):
 first,*rest=value.split('_');return first+''.join(v[:1].upper()+v[1:] for v in rest)

class Native:
 def __init__(self,root):self.root=Path(root)
 @lru_cache(maxsize=None)
 def source(self,kind):return (self.root/(kind+'.cs')).read_text(encoding='utf8')
 @lru_cache(maxsize=None)
 def fields(self,kind):
  return tuple((int(tag),camel(name),fmt,typ[5:-1] if typ.startswith('List<') else typ,typ.startswith('List<'),default) for default,tag,name,fmt,typ in PATTERN.findall(self.source(kind)))
 def message(self,kind,raw):
  wire=decode(raw);rows=self.fields(kind);out={}
  unknown=set(wire)-{r[0] for r in rows}
  if unknown:raise ValueError(f'Unknown native {kind} fields: {sorted(unknown)}')
  for tag,key,fmt,typ,many,default in rows:
   norm=ALIASES.get(typ,typ)
   def convert(value):
    if norm=='string':return value.decode('utf8')
    if norm=='bool':return bool(value)
    if norm in ('int','uint','long','ulong'):
     n=(value>>1)^-(value&1) if fmt=='ZigZag' else value-(1<<64) if norm in ('int','long') and value>=1<<63 else value
     return str(n) if norm in ('long','ulong') else n
    if norm in ('float','double'):return struct.unpack('<f' if norm=='float' else '<d',value.to_bytes(4 if norm=='float' else 8,'little'))[0]
    if 'public enum ' in self.source(typ):return value
    return self.message(typ,value)
   if tag in wire:
    values=[convert(v) for v in wire[tag]];out[key]=values if many else values[0]
   elif many:out[key]=[]
   elif norm=='string':out[key]=''
   elif norm=='bool':out[key]=default=='True'
   elif norm in ('long','ulong'):out[key]=str(int(default or '0'))
   elif norm in ('int','uint','float','double'):out[key]=float(default or '0') if norm in ('float','double') else int(default or '0')
   elif default=='null' or not default:out[key]=None
   else:out[key]=int(re.search(r'\((-?\d+)\)',default)[1])
  return out

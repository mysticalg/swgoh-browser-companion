"""Strict native message encoding only. No combat admission or account transport."""
import gzip,json,math,struct
from pathlib import Path
from protocol import field,varint
with gzip.open(Path(__file__).with_name('battle-wire-schema.json.gz'),'rt',encoding='utf8') as f:SCHEMA=json.load(f)

def normalized(key):return key.replace('_','').lower()

def encode(name,values,*,_depth=0):
 if _depth>64 or type(values) is not dict or name not in SCHEMA['messages']:raise ValueError('Explicit known native message is required')
 definitions={normalized(row['name']):row for row in SCHEMA['messages'][name]};seen=set();output=b''
 for key,value in values.items():
  if type(key) is not str:raise ValueError('Native field names must be strings')
  canonical=normalized(key)
  if canonical not in definitions or canonical in seen:raise ValueError('Unknown or duplicate native field: '+key)
  seen.add(canonical);row=definitions[canonical];kind=row['type'];tag=row['tag']
  if row['repeated']:
   if type(value) not in (list,tuple):raise ValueError('Ordered repeated native values are required')
   items=value
  else:items=[value]
  for item in items:
   if kind in SCHEMA['messages']:output+=field(tag,encode(kind,item,_depth=_depth+1))
   elif kind=='string':
    if type(item) is not str:raise ValueError('Native string required')
    output+=field(tag,item)
   elif kind in ('float','double'):
    if type(item) not in (int,float) or not math.isfinite(item):raise ValueError('Finite native floating value required')
    output+=varint(tag*8+(5 if kind=='float' else 1))+struct.pack('<f' if kind=='float' else '<d',item)
   else:
    if kind=='bool':
     if type(item) is not bool:raise ValueError('Native boolean required')
     item=int(item)
    elif type(item) is not int:raise ValueError('Native integer required')
    if kind in SCHEMA['enums']:
     if item not in SCHEMA['enums'][kind]:raise ValueError('Unknown native enum value')
    elif kind!='bool':
     if kind not in ('int','long','uint','ulong'):raise ValueError('Unsupported native scalar type')
     bits=64 if kind in ('long','ulong') else 32;unsigned=kind.startswith('u')
     if not (0 if unsigned else -(1<<(bits-1)))<=item< (1<<bits if unsigned else 1<<(bits-1)):raise ValueError('Native integer outside its wire range')
    output+=field(tag,item if item>=0 else item+(1<<64))
 return output

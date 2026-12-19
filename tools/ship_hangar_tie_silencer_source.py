"""Read-only exact UnitDef/prefab source and immutable hangar dependencies."""
import sys,os,json,struct,hashlib,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];ACTOR=ROOT if (ROOT/'assets/ship-hangar/catalogue.json').is_file() else ROOT.parent/'swgoh-cantina-patrons';OUT=ROOT/'assets/ship-hangar-tie-silencer';WORK=ROOT/'work/ship-hangar-tie-silencer';PIN='f96d4f14cb53b23a1bc1d1a92783e0266d3db3ae';BASE='5ce9bff6fdeec32948d6c858eb5514ac12fda1f1';DEFS_SHA='74acc1c9cbaf5a3310dae415282b5f4faf43a115bdd1debf7ba3bb2fcc5a12f8';PREFAB='unit.tie_silencer_pre';BUNDLE_SHA='5347505661d1b4d5f039d0526667b1a112dc16beb04b920e182071e8297aaa98'
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(path,data):
 if not any(path.resolve().is_relative_to(p.resolve()) for p in [OUT,WORK]):raise ValueError('Outside owned Silencer paths')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((json.dumps(data,indent=2,allow_nan=False)+'\n').encode())
def pin(relative,binary=False):
 current=(ACTOR/relative).read_bytes()
 # Imported primary packages need not carry the producer clone's git history.
 # Reuse its immutable descriptor pins, never infer equal files from names.
 cap=OUT/'capability.json'
 if ACTOR==ROOT and cap.is_file():
  descriptor=json.loads(cap.read_bytes());proof=descriptor['dependencies'].get(relative)
  if proof is None:
   item=next((a for a in descriptor['sharedBaseTextures'] if 'assets/ship-hangar/'+a['file']==relative),None)
   if not item:raise ValueError('Unpinned imported dependency '+relative)
   proof=dict(path=relative,commit=PIN,gitBlobSha256=item['sha256'],textNewlinesOnlyMayDiffer=False)
  normalized=current if binary else current.replace(b'\r\n',b'\n')
  if sha(normalized)!=proof['gitBlobSha256']:raise ValueError('Pinned read-only dependency differs '+relative)
  return dict(proof,workingSha256=sha(current))
 original=subprocess.check_output(['git','-C',str(ACTOR),'show',PIN+':'+relative])
 if original!=current and (binary or original.replace(b'\r\n',b'\n')!=current.replace(b'\r\n',b'\n')):raise ValueError('Pinned read-only dependency differs '+relative)
 return dict(path=relative,commit=PIN,gitBlobSha256=sha(original),workingSha256=sha(current),textNewlinesOnlyMayDiffer=not binary)
PINS={p:pin(p) for p in ['tools/ship_hangar_export.py','tools/ship_hangar_source.py','tools/extract_cantina_assets.py','ship-hangar/view.mjs','ship-hangar/materials.mjs','ship-hangar/projection.mjs','assets/ship-hangar/catalogue.json','assets/ship-hangar/shader-source/catalogue.json']}
sys.path.insert(0,str(ACTOR/'tools'));sys.path.insert(0,str(ACTOR/'work/python'));sys.path.insert(0,str(ROOT/'tools'))
import numpy as np
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps,local_matrix,mesh_arrays,REFLECTION
import ship_hangar_export as exporter

def varint(raw,at):
 result=shift=0
 while True:
  if at>=len(raw) or shift>63:raise ValueError('Invalid source varint')
  b=raw[at];at+=1;result|=(b&127)<<shift
  if not b&128:return result,at
  shift+=7
def wire(raw):
 rows=[];at=0
 while at<len(raw):
  begin=at;tag,at=varint(raw,at);field,kind=tag>>3,tag&7
  if not field:raise ValueError('Invalid source field')
  if kind==0:value,at=varint(raw,at);value_at=begin
  elif kind==2:
   n,at=varint(raw,at);value_at=at;value=raw[at:at+n];at+=n
   if at>len(raw):raise ValueError('Truncated source field')
  elif kind in [1,5]:n=8 if kind==1 else 4;value_at=at;value=raw[at:at+n];at+=n
  else:raise ValueError('Unsupported source wire kind')
  rows.append(dict(field=field,wireType=kind,value=value,begin=begin,valueOffset=value_at,end=at))
 return rows

def schema_proof():
 try:
  from cantina_modern_home_state_probe import Metadata
  from cantina_modern_content_probe import fields
 except ModuleNotFoundError:
  # Revalidate the sealed native attribute receipt directly when producer-only
  # metadata convenience modules are not part of the primary deployment.
  proof=json.loads((OUT/'source/unitdef.json').read_bytes())['schemaProof']
  raw=Path(proof['metadataPath']).read_bytes()
  if sha(raw)!='9218503a79be217b31f544fc04a100470f6656f67348a9b85f775280c331a2fb' or sha(raw)!=proof['metadataSha256']:raise ValueError('Pinned native metadata changed')
  expected={'Id':1,'UnitPrefab':2,'CombatType':19,'BaseId':26}
  if {r['field']['name']:r['wireField'] for r in proof['fields']}!=expected:raise ValueError('Pinned native schema receipt changed')
  for row in proof['fields']:
   data=bytes.fromhex(row['rawAttributeHex']);at=row['attributeDataOffset']
   if raw[at:at+len(data)]!=data or sha(data)!=row['rawAttributeSha256']:raise ValueError('Original field attribute bytes changed')
   count,at=varint(data,0);at+=count*4
   if data[at:at+4]!=bytes([1,0,3,8]):raise ValueError('Original native ProtoMember I4 signature changed')
   encoded,_=varint(data,at+4)
   if (encoded>>1)^-(encoded&1)!=row['wireField']:raise ValueError('Native ProtoMember tag changed')
  for row in proof['combatType']['literals']:
   encoded,end=varint(raw,row['offset'])
   if raw[row['offset']:end].hex()!=row['encodedHex'] or (encoded>>1)^-(encoded&1)!=row['value']:raise ValueError('Native CombatType literal changed')
  return proof
 m=Metadata();t=next(m.type(i) for i in range(m.s[19][2]) if m.type(i)['name']=='UnitDef' and m.type(i)['namespace']=='Protos');wanted={'Id':1,'UnitPrefab':2,'CombatType':19,'BaseId':26};image=next(j for j in range(m.s[20][2]) if m.string(struct.unpack_from('<I',m.raw,m.s[20][0]+j*36)[0])=='ProtoOutput.dll');start,count=struct.unpack_from('<II',m.raw,m.s[20][0]+image*36+28);attrs={}
 for j in range(start,start+count):
  token,offset=struct.unpack_from('<II',m.raw,m.s[25][0]+j*8);attrs[token]=(j,offset)
 proofs=[]
 for f in fields(m,t['index']):
  if f['name'] not in wanted:continue
  index,offset=attrs[int(f['token'],16)];end=struct.unpack_from('<II',m.raw,m.s[25][0]+(index+1)*8)[1];data=m.raw[m.s[24][0]+offset:m.s[24][0]+end];n,at=varint(data,0);constructors=struct.unpack_from('<'+'I'*n,data,at);at+=n*4;method=constructors[0];mp=m.s[5][0]+method*32;name=m.string(struct.unpack_from('<I',m.raw,mp)[0]);decl=m.type(struct.unpack_from('<H',m.raw,mp+4)[0])
  if name!='.ctor' or decl['namespace']!='ProtoBuf' or decl['name']!='ProtoMemberAttribute' or data[at:at+4]!=bytes([1,0,3,8]):raise ValueError('Original ProtoMember shape changed')
  encoded,_=varint(data,at+4);tag=(encoded>>1)^-(encoded&1)
  if tag!=wanted[f['name']]:raise ValueError('Original protocol field changed')
  proofs.append(dict(field=f,wireField=tag,attributeConstructorMethodIndex=method,attributeConstructorType=decl,attributeDataOffset=m.s[24][0]+offset,rawAttributeHex=data.hex(),rawAttributeSha256=sha(data)))
 enum=next(m.type(i) for i in range(m.s[19][2]) if m.type(i)['name']=='CombatType' and m.type(i)['namespace']=='Protos');defaults={struct.unpack_from('<iii',m.raw,m.s[7][0]+j*12)[0]:struct.unpack_from('<iii',m.raw,m.s[7][0]+j*12) for j in range(m.s[7][2])};literals=[]
 for f in fields(m,enum['index']):
  if f['name']=='value__':continue
  d=defaults[f['index']];at=m.s[8][0]+d[2];encoded,end=varint(m.raw,at);value=(encoded>>1)^-(encoded&1);literals.append(dict(name=f['name'],value=value,offset=at,encodedHex=m.raw[at:end].hex()))
 if {x['name']:x['value'] for x in literals}!={'CHARACTER':1,'SHIP':2}:raise ValueError('Original protocol enum changed')
 return dict(metadataPath=str(m.path),metadataSha256=sha(m.raw),unitDefType=t,fields=proofs,combatType=dict(type=enum,literals=literals),meaning='Original ProtoBuf.ProtoMemberAttribute constructor I4 tags and protocol enum literals decoded from installed metadata39 signed-compressed arguments/defaults, not field-declaration order or native CombatTypeEnum ordinals.')

def definitions():
 root=Path('C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/GameData');found=[(p,p.read_bytes()) for p in root.iterdir() if p.is_file() and p.name.endswith('_0000003000000000')];found=[(p,b) for p,b in found if sha(b)==DEFS_SHA]
 if len(found)!=1:raise ValueError('Exact authoritative source UnitDef shard unavailable')
 path,raw=found[0];groups={};records=[]
 for outer in wire(raw):
  if outer['field']!=1 or outer['wireType']!=2:continue
  fields=wire(outer['value']);d={f['field']:f['value'] for f in fields};base=d[26].decode();kind=d.get(19,1);groups.setdefault(base,set()).add(kind)
  if base!='TIESILENCER':continue
  if d[2].decode()!=PREFAB or kind!=2:raise ValueError('Original exact ship/prefab mapping differs')
  records.append(dict(id=d[1].decode(),baseId=base,unitPrefab=d[2].decode(),combatType=kind,nameKey=d[4].decode(),outerField=1,recordOffset=outer['valueOffset'],recordBytes=len(outer['value']),recordSha256=sha(outer['value']),selectedFields=[dict(field=f['field'],wireType=f['wireType'],offset=f['begin'],end=f['end']) for f in fields if f['field'] in [1,2,19,26]]))
 counts=dict(baseDefinitions=len(groups),characters=sum(v=={1} for v in groups.values()),ships=sum(v=={2} for v in groups.values()))
 if counts!=dict(baseDefinitions=534,characters=459,ships=75) or len(records)!=7:raise ValueError('Authoritative shard cardinality/rarity mapping differs')
 return dict(sourcePath=str(path),sourceSha256=DEFS_SHA,counts=counts,definition=dict(id='TIESILENCER',type=2,unitPrefab=PREFAB,nameKey='UNIT_TIESILENCER_NAME'),records=records,schemaProof=schema_proof(),ownership='Source definitions only; no account/owned rows inspected or packaged')

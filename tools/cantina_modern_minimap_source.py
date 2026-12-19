"""Read-only source audit/export for the exact original Home minimap."""
import sys,os,json,struct,hashlib,re
from pathlib import Path
sys.dont_write_bytecode=True
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import UnityPy
import numpy as np
from UnityPy.helpers.CompressionHelper import decompress_lz4
from disassemble_cantina_shaders import disassemble
import cantina_modern_home_state_probe as probe
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'assets/cantina-modern-minimap';WORK=ROOT/'work/cantina-modern-minimap';probe.WORK=WORK
sha=lambda raw:hashlib.sha256(raw).hexdigest()
def save(path,value):
 if not any(path.resolve().is_relative_to(p.resolve()) for p in [WORK,OUT]):raise ValueError('Outside new minimap outputs')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((json.dumps(value,indent=2,allow_nan=False)+'\n').encode())
def main():
 specbytes=(ROOT/'assets/cantina-modern/scene-spec.json').read_bytes();spec=json.loads(specbytes);meta=probe.Metadata();pe=probe.NativePE(unwind=False)
 records=[]
 for index in [2776,2777]:
  result=meta.methods(index,pe);t=result['type'];result['fields']=[]
  for i in range(t['fieldStart'],t['fieldStart']+t['fieldCount']):
   name,ty,token=struct.unpack_from('<3I',meta.raw,meta.s[11][0]+i*12);result['fields'].append({'index':i,'name':meta.string(name),'typeIndex':ty,'token':hex(token)})
  for method in result['methods']:
   start=int(method['rva'],16)
   if not 0x17d8000<=start<0x17da000:continue
   following=[int(m['rva'],16) for m in result['methods'] if int(m['rva'],16)>start]
   end=min(following) if following else start+0x80
   method['fullBoundedSource']=probe.excerpt(pe,start,end)
  records.append(result)
 env=UnityPy.load(str(probe.GAME/'SWGoH_Data/level2'));obj=next(o for o in env.objects if o.path_id==5478 and o.assets_file.name=='level2');raw=obj.get_raw_data();component=next(c for n in spec['nodes'] for c in n['components'] if c['id']=='5478')
 if sha(raw)!=component['nativeSha256']:raise ValueError('Original HomeArenaMapComponent differs')
 WORK.mkdir(parents=True,exist_ok=True);(WORK/'component5478.bin').write_bytes(raw)
 save(WORK/'controller-source.json',{'sceneSpecSha256':sha(specbytes),'component':component,'rawHex':raw.hex(),'types':records})
 shaders=UnityPy.load(str(probe.GAME/'SWGoH_Data/resources.assets'));obj=next(o for o in shaders.objects if o.path_id==809 and o.assets_file.name=='resources.assets');shader=next(s for s in spec['shaders'] if s['id']=='resources.assets:809');s=obj.read()
 if sha(obj.get_raw_data())!=shader['sha256']:raise ValueError('Original809 differs')
 programs=[]
 for p,platform in enumerate(s.platforms):
  for seg,(off,n,size) in enumerate(zip(s.offsets[p],s.compressedLengths[p],s.decompressedLengths[p])):
   blob=decompress_lz4(bytes(s.compressedBlob[off:off+n]),size);count=struct.unpack_from('<I',blob)[0];entries=[struct.unpack_from('<III',blob,4+i*12) for i in range(count)]
   for match in re.finditer(b'DXBC',blob):
    at=match.start();n=struct.unpack_from('<I',blob,at+24)[0];entry=next(i for i,(off,l,_) in enumerate(entries) if off<=at<off+l);code=blob[at:at+n];assembly='\n'.join(line.rstrip() for line in disassemble(code).splitlines())+'\n';name=f'809-{platform}-{seg}-{entry}';(WORK/(name+'.asm')).write_text(assembly,encoding='utf8');(OUT/'source').mkdir(parents=True,exist_ok=True);(OUT/'source'/(name+'.dxbc')).write_bytes(code);(OUT/'source'/(name+'.asm')).write_bytes(assembly.encode());programs.append({'entry':entry,'dxbcSha256':sha(code),'dxbc':'source/'+name+'.dxbc','assemblySha256':sha(assembly.encode()),'assembly':'source/'+name+'.asm'})
 mesh=next(m for m in spec['meshes'] if m['id']=='sharedassets2.assets:349');renderer=next(r for r in spec['renderers'] if r['id']=='3915');material=next(m for m in spec['materials'] if m['id']=='sharedassets2.assets:29');meshbytes=(ROOT/'assets/cantina-modern'/mesh['path']).read_bytes()
 if sha(meshbytes)!=mesh['sha256']:raise ValueError('Exact original minimap mesh changed')
 proofs={}
 for name in ['position','normal','uv','color']:
  a=mesh['attributes'][name];values=np.frombuffer(meshbytes,dtype=a['type'],offset=a['offset'],count=a['count']*a['itemSize']).reshape(a['count'],a['itemSize']);proofs[name]={'sha256':sha(values.tobytes()),'itemSize':a['itemSize'],'count':a['count']}
 indices=mesh['attributes']['index'];values=np.frombuffer(meshbytes,dtype=indices['type'],offset=indices['offset'],count=indices['count']);selected=[];drawgroups=[];cursor=0
 for i in range(renderer['groups']['count']):
  group=mesh['groups'][renderer['groups']['first']+i];selected.extend(values[group['start']:group['start']+group['count']]);drawgroups.append({'start':cursor,'count':group['count'],'materialIndex':min(i,len(renderer['materials'])-1)});cursor+=group['count']
 # Exact metadata-order Unity serialized payload. No inferred/current board data.
 fields=records[1]['fields'];offset=32;materialize=struct.unpack_from('<iq',raw,offset);offset+=12;palette={}
 for field in fields[4:24]:palette[field['name']]=list(struct.unpack_from('<4f',raw,offset));offset+=16
 if offset!=364:raise ValueError('Original palette field order changed')
 zonecount=struct.unpack_from('<i',raw,offset)[0];offset+=4;zones=[]
 for _ in range(zonecount):
  away=raw[offset];offset=(offset+4)&~3;n=struct.unpack_from('<i',raw,offset)[0];offset+=4;zone=raw[offset:offset+n].decode('utf8');offset=(offset+n+3)&~3;zones.append({'IsAwayZone':bool(away),'ZoneId':zone})
 mainrenderer=struct.unpack_from('<iq',raw,offset);offset+=12
 if offset!=len(raw) or materialize!=(0,5362) or mainrenderer!=(0,3915) or zonecount!=8:raise ValueError('Original controller mapping changed')
 data={'schema':'modern-native-minimap/v1','sceneSpecSha256':sha(specbytes),'baseCommit':'1e21851b8f3f6ac8711b7c41db4c126d496114c5','shader':shader,'programs':programs,'material':material,'mesh':mesh,'renderer':renderer,'geometryProofs':proofs,'indexSha256':sha(np.asarray(selected,dtype='<u4').tobytes()),'drawGroups':drawgroups,'texture':next(t for t in spec['textures'] if t['id']=='resources.assets:456'),'controller':{'component':component,'rawHex':raw.hex(),'palette':palette,'zoneSections':zones,'mainRenderer':3915,'materializeComponent':5362,'types':records,'constructorPhase':{'kind':'native-constructor-not-applied','zoneVectorCount':256,'initialValues':'managed-zero-initialized-vector-array','allocationLengthLiteralRva':'0x17d9281','fieldStoreRva':'0x17d942c','applyClearsMissingZonePairsRvas':['0x17d8328','0x17d8330','0x17d8344','0x17d8349'],'applyUploadsBeforeSetActiveRvas':['0x17d83f3','0x17d8467','0x17d8553','0x17d8571']}}}
 save(WORK/'shader-source.json',data);save(OUT/'source.json',data)
 print(json.dumps({'programs':len(programs),'controllerBytes':len(raw),'fields':records[1]['fields'],'arenaZoneFields':records[0]['fields']},indent=2))
if __name__=='__main__':main()

"""Recover exact installed 687/821 and pinned immutable Modern bindings, read-only."""
import os,sys,json,hashlib,struct,re,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'work/python'))
import UnityPy
import numpy as np
from UnityPy.helpers.CompressionHelper import decompress_lz4
from disassemble_cantina_shaders import disassemble
OUT=ROOT/'assets/cantina-modern-hologram-shaders';WORK=ROOT/'work/cantina-modern-hologram-shaders'
FOREIGN=ROOT.parent/'swgoh-quest-overlay';PIN='62c7be0'
sha=lambda b:hashlib.sha256(b).hexdigest()
def pinned(path):return subprocess.run(['git','-C',str(FOREIGN),'show',f'{PIN}:{path}'],check=True,capture_output=True).stdout
def write(path,data):
 path=path.resolve()
 if not any(path.is_relative_to(r.resolve()) for r in [OUT,WORK]):raise ValueError('Outside owned outputs')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
def dump(path,data):write(path,(json.dumps(data,indent=2,allow_nan=False)+'\n').encode())
def run():
 specbytes=pinned('assets/cantina-modern/scene-spec.json');spec=json.loads(specbytes);game=Path(r'C:\Program Files\EA Games\SWGoH\SWGoH_Data\resources.assets');env=UnityPy.load(str(game));shaders={};sourcefile=sha(game.read_bytes())
 for obj in env.objects:
  if obj.assets_file.name!='resources.assets' or obj.path_id not in [687,821]:continue
  pid=obj.path_id;s=obj.read();tree=obj.read_typetree();programs=[];parameters=[]
  original=pinned(f'assets/cantina-modern/shaders/resources.assets_{pid}.unity-shader.bin')
  if sha(original)!=sha(obj.get_raw_data()):raise ValueError('Installed/pinned shader revision differs')
  for pi,platform in enumerate(s.platforms):
   for segment,(offset,length,size) in enumerate(zip(s.offsets[pi],s.compressedLengths[pi],s.decompressedLengths[pi])):
    raw=decompress_lz4(bytes(s.compressedBlob[offset:offset+length]),size);count=struct.unpack_from('<I',raw)[0];entries=[struct.unpack_from('<III',raw,4+i*12) for i in range(count)]
    for i,(start,n,_) in enumerate(entries):
     if b'DXBC' not in raw[start:start+n]:
      blob=raw[start:start+n];filename=f'source/{pid}-{platform}-{segment}-{i}.params.bin';write(OUT/filename,blob);symbols=[]
      for symbol in ['_RimPower','_WorldSpaceCameraPos','_HoloColor']:
       at=blob.find(symbol.encode())
       if at<0:continue
       if struct.unpack_from('<I',blob,at-4)[0]!=len(symbol):raise ValueError('Parameter string layout changed')
       values=struct.unpack_from('<6i',blob,(at+len(symbol)+3)&~3);symbols.append(dict(name=symbol,serializedOffset=at,rawFields=values,byteIndex=values[-1]))
      parameters.append(dict(entry=i,file=filename,sha256=sha(blob),variantSymbols=symbols))
    for match in re.finditer(b'DXBC',raw):
     at=match.start();n=struct.unpack_from('<I',raw,at+24)[0]
     if n<32 or at+n>len(raw):raise ValueError('Invalid DXBC')
     entry=next(i for i,(off,l,_) in enumerate(entries) if off<=at<off+l);code=raw[at:at+n];asm='\n'.join(line.rstrip() for line in disassemble(code).splitlines())+'\n';name=f'{pid}-{platform}-{segment}-{entry}';write(OUT/'source'/f'{name}.dxbc',code);write(OUT/'source'/f'{name}.asm',asm.encode());programs.append(dict(entry=entry,platform=platform,segment=segment,stage='vertex' if '\nvs_' in asm else 'fragment',dxbcFile=f'source/{name}.dxbc',dxbcSha256=sha(code),assemblyFile=f'source/{name}.asm',assemblySha256=sha(asm.encode())))
  shaders[str(pid)]=dict(id=f'resources.assets:{pid}',name=s.m_ParsedForm.m_Name,serializedSha256=sha(obj.get_raw_data()),parsedForm=tree['m_ParsedForm'],programs=programs,parameters=parameters)
 wanted={f'resources.assets:{i}' for i in [687,821]};materials=[m for m in spec['materials'] if m['shader'] in wanted];mid={m['id'] for m in materials};bindings=[]
 for r in spec['renderers']:
  for slot,m in enumerate(r['materials']):
   if m in mid:bindings.append(dict(rendererId=r['id'],nodeId=r['nodeId'],materialSlot=slot,materialId=m,meshId=r['mesh'],rendererType=r['type'],staticBatched=r['staticBatched'],geometryWorldMatrix=r.get('geometryWorldMatrix'),groups=r['groups']))
 textureids={t['texture'] for m in materials for t in m['textures'] if t['texture']};textures=[t for t in spec['textures'] if t['id'] in textureids];meshids={b['meshId'] for b in bindings}
 meshes=[m for m in spec['meshes'] if m['id'] in meshids]
 for m in meshes:
  raw=pinned('assets/cantina-modern/'+m['path'])
  if sha(raw)!=m['sha256']:raise ValueError('Original geometry drift')
  m['hologramAttributeProofs']={}
  for name in ['position','normal','uv']:
   a=m['attributes'].get(name)
   if not a:continue
   data=np.frombuffer(raw,dtype=a['type'],count=a['count']*a['itemSize'],offset=a['offset']).reshape(a['count'],a['itemSize'])
   if name=='normal' and a['itemSize']==4:data=data[:,:3].copy()
   m['hologramAttributeProofs'][name]=dict(sha256=sha(data.tobytes()),itemSize=data.shape[1],count=a['count'])
  index=m['attributes']['index'];indices=np.frombuffer(raw,dtype=index['type'],count=index['count']*index['itemSize'],offset=index['offset'])
  for b in [b for b in bindings if b['meshId']==m['id']]:
   r=next(r for r in spec['renderers'] if r['id']==b['rendererId']);selected=[];groups=[];cursor=0
   for i in range(r['groups']['count']):
    g=m['groups'][r['groups']['first']+i];selected.extend(indices[g['start']:g['start']+g['count']]);groups.append(dict(start=cursor,count=g['count'],materialIndex=min(i,len(r['materials'])-1)));cursor+=g['count']
   b['indexSha256']=sha(np.array(selected,dtype='<u4').tobytes());b['drawGroups']=groups
 data=dict(schema='cantina-modern-hologram-source/v1',foreignCommit=subprocess.run(['git','-C',str(FOREIGN),'rev-parse',PIN],capture_output=True,text=True,check=True).stdout.strip(),sceneSpecSha256=sha(specbytes),resourcesSha256=sourcefile,shaders=shaders,materials=materials,textures=textures,bindings=bindings,meshes=meshes)
 dump(OUT/'source.json',data);print(json.dumps(dict(shaders={k:dict(name=v['name'],programs=len(v['programs'])) for k,v in shaders.items()},materials=len(materials),bindings=len(bindings),textures=len(textures)),indent=2))
if __name__=='__main__':run()

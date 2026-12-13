"""Read-only original saber attachment/effect recovery; output only its namespace."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json,hashlib,struct,re,argparse,gc
from pathlib import Path
import UnityPy
from extract_cantina_assets import DEFAULT_CACHE,bundle_data,load_bundle,local_matrix
from extract_modern_cantina_assets import clean
from disassemble_cantina_shaders import disassemble
from UnityPy.helpers.CompressionHelper import decompress_lz4
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/roster-room-native-weapons'
WORK=ROOT/'work/roster-room-native-weapons'
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,b):
 p=p.resolve()
 if not any(p.is_relative_to(a.resolve()) for a in (OUT,WORK)):raise ValueError('Not a weapons output')
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
def safe(x):
 if isinstance(x,(bytes,bytearray)):return dict(bytes=len(x),sha256=sha(x))
 if isinstance(x,dict):return {str(k):safe(v) for k,v in x.items()}
 if isinstance(x,list):return [safe(v) for v in x]
 return x
def dump(p,x):write(p,(json.dumps(safe(clean(x)),separators=(',',':'),allow_nan=False)+'\n').encode())
def recover_shader(obj):
 shader=obj.read();tree=obj.read_typetree();digest=sha(obj.get_raw_data());programs=[];seen=set()
 for pi,platform in enumerate(shader.platforms):
  offsets=shader.offsets[pi];lengths=shader.compressedLengths[pi];sizes=shader.decompressedLengths[pi]
  if not isinstance(offsets,list):offsets=[offsets];lengths=[lengths];sizes=[sizes]
  for seg,(off,n,size) in enumerate(zip(offsets,lengths,sizes)):
   raw=decompress_lz4(bytes(shader.compressedBlob[off:off+n]),size)
   for match in re.finditer(b'DXBC',raw):
    at=match.start()
    if at+32>len(raw):continue
    n=struct.unpack_from('<I',raw,at+24)[0];code=raw[at:at+n]
    if n<32 or len(code)!=n or sha(code) in seen:continue
    seen.add(sha(code));text=disassemble(code);base='shaders/'+digest[:16]+'-'+str(len(programs))
    write(OUT/(base+'.dxbc'),code);write(OUT/(base+'.asm'),text.encode())
    programs.append(dict(file=base+'.dxbc',assembly=base+'.asm',sha256=sha(code),platform=platform,segment=seg,offset=at,stage='vertex' if '\nvs_' in text else 'pixel'))
 return dict(sha256=digest,name=tree['m_ParsedForm']['m_Name'],assetFile=obj.assets_file.name,pathId=str(obj.path_id),parsed=tree['m_ParsedForm'],programs=programs)
def recover(model,record,full=False,include_animation=False):
 path=bundle_data(DEFAULT_CACHE,record['sourceBundle']);digest=sha(path.read_bytes())
 if digest!=record['sourceBundleSha256']:raise ValueError('Pinned source bundle changed '+model)
 if full:env,_,_=load_bundle(DEFAULT_CACHE,record['sourceBundle'],include_animation=include_animation)
 else:env=UnityPy.load(str(path))
 objs={o.path_id:o for o in env.objects if o.assets_file.name==record['sourceAssetsFile']}
 ts={};gos={}
 for o in objs.values():
  if o.type.name=='Transform':ts[o.path_id]=o.read()
  elif o.type.name=='GameObject':gos[o.path_id]=o.read()
 bygo={t.m_GameObject.m_PathID:i for i,t in ts.items()}
 roots=[i for i,t in ts.items() if 'vfx_swd_saber' in gos[t.m_GameObject.m_PathID].m_Name.lower()]
 result=dict(modelKey=model,modelSha256=record['modelSha256'],sourceBundle=record['sourceBundle'],sourceBundleSha256=digest,sourceAssetsFile=record['sourceAssetsFile'],effects=[])
 def desc(i):
  t=ts[i];return dict(transformPathId=str(i),gameObjectPathId=str(t.m_GameObject.m_PathID),name=gos[t.m_GameObject.m_PathID].m_Name,parentTransformPathId=str(t.m_Father.m_PathID),matrix=local_matrix(t).reshape(16,order='F').tolist(),active=bool(gos[t.m_GameObject.m_PathID].m_IsActive),components=[dict(type=c.component.deref().type.name,pathId=str(c.component.m_PathID),sha256=sha(c.component.deref().get_raw_data()),**(dict(tree=c.component.deref().read_typetree()) if full else {})) for c in gos[t.m_GameObject.m_PathID].m_Component if c.component.deref().type.name!='Transform'])
 for r in roots:
  queue=[r];nodes=[]
  while queue:
   i=queue.pop(0);nodes.append(desc(i));queue.extend(c.m_PathID for c in ts[i].m_Children)
  chain=[];at=ts[r].m_Father.m_PathID
  while at in ts:
   chain.append(desc(at));at=ts[at].m_Father.m_PathID
  effect=dict(rootTransformPathId=str(r),name=nodes[0]['name'],nodes=nodes,attachmentAncestors=[{k:v for k,v in n.items() if k!='components'} for n in chain])
  if full:
   refs={}
   def addref(ptr):
    if not ptr.m_PathID:return
    o=ptr.deref();key=o.assets_file.name+':'+str(o.path_id)
    if key in refs:return
    refs[key]=dict(type=o.type.name,pathId=str(o.path_id),assetFile=o.assets_file.name,sha256=sha(o.get_raw_data()),tree=o.read_typetree())
    if o.type.name=='Material':
     m=o.read();s=m.m_Shader.deref();sd=recover_shader(s);refs[key]['shader']=sd
     for _,v in m.m_SavedProperties.m_TexEnvs:
      if v.m_Texture.m_PathID:addref(v.m_Texture)
    if o.type.name=='Texture2D':
     import io
     data=io.BytesIO();o.read().image.save(data,format='PNG');filename='textures/'+sha(o.get_raw_data())+'.png';write(OUT/filename,data.getvalue());refs[key]['image']=dict(file=filename,sha256=sha(data.getvalue()))
   for n in nodes:
    go=gos[int(n['gameObjectPathId'])]
    for cc in go.m_Component:
     o=cc.component.deref();v=o.read()
     if o.type.name in ('ParticleSystemRenderer','SpriteRenderer','MeshRenderer'):
      for p in v.m_Materials:addref(p)
     elif o.type.name=='Animation':
      for p in v.m_Animations:addref(p)
     elif o.type.name=='MonoBehaviour':addref(v.m_Script)
   effect['references']=refs
  result['effects'].append(effect)
 return result
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--audit',action='store_true');args=parser.parse_args()
 catalogue=json.loads((ROOT/'assets/roster-room-source-evidence/catalogue.json').read_text())['models']
 wanted=list(catalogue) if args.audit else ['vader','obiwanep4','yodagrandmaster','luke_jediknight']
 rows=[]
 for i,m in enumerate(wanted):
  r=recover(m,catalogue[m],not args.audit);rows.append(r)
  if r['effects']:print(m,len(r['effects']),flush=True)
  if i%20==0:dump(WORK/('audit-progress.json' if args.audit else 'source-progress.json'),rows)
  gc.collect()
 target='audit.json' if args.audit else 'source.json';dump(OUT/target,dict(schema='native-roster-weapons/v1',models=rows));print('DONE',len(rows),target)
if __name__=='__main__':main()

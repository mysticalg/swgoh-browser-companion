"""Compact integration/provenance index; no source or foreign-checkout writes."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'assets/cantina-modern-matcap';OTHER=ROOT.parent/'swgoh-quest-overlay'
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def main():
 s=json.loads((OUT/'source.json').read_bytes());scene=json.loads((OTHER/'assets/cantina-modern/scene-spec.json').read_bytes());homePath=OTHER/'assets/cantina-modern-home-state/catalogue.json';globalsPath=OTHER/'assets/cantina-modern-engine-globals/catalogue.json';home=json.loads(homePath.read_bytes());engine=json.loads(globalsPath.read_bytes());rs=scene['settings']['RenderSettings']
 context=dict(schema='cantina-modern-matcap-context/1',sceneSpecSha256=s['sceneSpecSha256'],engineGlobalsCatalogueSha256=sha(globalsPath.read_bytes()),homeStateCatalogueSha256=sha(homePath.read_bytes()),projectColorSpace=engine['projectColorSpace'],authoredAmbient={k:v for k,v in rs.items() if 'Ambient' in k},homeEnvironmentPolicy=home['environmentPolicy'],limits=['Authored ambientLight and transfer ordering do not prove currently packed unity_SH* vectors, forward key/point lights or runtime overrides.','Shader712 has no compiled fog path in these selected variants. Do not inject another fog stage.','Fixed review SH/key values in fixture are explicitly APP inputs. Final native backbuffer/output transfer is not established.'])
 dump(OUT/'context-evidence.json',context)
 bindings=[]
 for r in s['renderers']:
  bindings.append(dict(rendererId=r['id'],nodeId=r['nodeId'],meshId=r['mesh'],meshSha256=next(m['sha256'] for m in s['meshes'] if m['id']==r['mesh']),materialIds=r['materials'],authoredVisible=r['authoredVisible'],type=r['type'],status='unavailable-keyword-selection' if r['id']=='4481' else 'supported-with-explicit-draw-context',reason='m135 saved keywords omit both green groups; 458/490/522/554 differ. No native runtime variant selector proof.' if r['id']=='4481' else None))
 files={str(p.relative_to(OUT)).replace('\\','/'):dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json'}
 dump(OUT/'manifest.json',dict(schema='cantina-modern-matcap/1',base=s['base'],shader=s['shader']['id'],shaderSerializedSha256=s['shader']['serializedSha256'],files=files,bindings=bindings,coverage=dict(total=15,supported=14,authoredVisible=11,supportedAuthoredVisible=10,supportedRigid=6,supportedSkinned=8,pending=['4481']),textureDependencies=[dict(id=t['id'],path='assets/cantina-modern/'+t['path'],pngSha256=t['pngSha256'],rgbaSha256=t['rgbaSha256']) for t in s['textures']],foreignFixturePins=dict(sceneAndRuntime='62c7be0',nativeNpc='ea0b689364f9008b530dc419dd5b2be094bdd311'),outputContract='Raw native Gamma arithmetic; NoColorSpace textures; no shader tone/output/fog encoding; parent retains final output policy.'))
 print(json.dumps(dict(files=len(files),supported=14,pending=['4481'])))
if __name__=='__main__':main()

import sys,json
sys.dont_write_bytecode=True
from ship_hangar_hmp_shader_source import ROOT,OUT,WORK,sha,write
def run():
 files={p.name:dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes())) for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ['manifest.json','.gitattributes']}
 source=json.loads((OUT/'source.json').read_text());dependencies={}
 for p in [ROOT/'ship-hangar/materials.mjs',ROOT/'ship-hangar/view.mjs',ROOT/'assets/ship-hangar/models/hmp_droid_gunship.glb',ROOT/'assets/ship-hangar/models/hmp_droid_gunship.json',ROOT/'assets/ship-hangar/shader-source/897986183306319113-22.asm',ROOT/'assets/ship-hangar/shader-source/897986183306319113-78.asm',ROOT/'work/cantina-modern-hologram-shaders/reference.mjs']:
  dependencies[p.relative_to(ROOT).as_posix()]=dict(sha256=sha(p.read_bytes().replace(b'\r\n',b'\n')) if p.suffix in ['.mjs','.asm'] else sha(p.read_bytes()),textNewlines='LF' if p.suffix in ['.mjs','.asm'] else None)
 for meta in source['glbMetadata']['textures']:
  tex=meta['extras'];p=ROOT/'assets/ship-hangar'/tex['file'];dependencies[p.relative_to(ROOT).as_posix()]=dict(sha256=sha(p.read_bytes()),bytes=p.stat().st_size)
 write(OUT/'manifest.json',dict(schema='ship-hangar-hmp-shader-manifest/v1',baseCommit=source['baseCommit'],files=files,dependencies=dependencies,supported=dict(prefab=source['model']['prefab'],modelSha256=source['model']['sha256'],materialSha256=[m['sha256'] for m in source['materials']],sourceShaders=['Custom/MatCap/Master Lit'],nativePrograms=[162,194,586,618],pose='Original static rigid source reference pose; no docking/animation'),limitations=['Only the exact two original HMP material profiles','APP display SH-constant/key lights and zero point light colors, not captured native globals','No active GREENCHANNEL2 choice claimed; both original alternatives proved equivalent for pinned neutral Tint2','No shared renderer/output/scene/account/runtime changes']))
 print(json.dumps(dict(files=len(files),dependencies=len(dependencies))))
if __name__=='__main__':run()

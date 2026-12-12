"""Export every obtainable native character, serially and with resumable receipts.

Run from the repository root. Source cache is read-only. Models are published
only after GLB structure and skin validation; frontend builds are incremental.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import argparse,gc,hashlib,json,struct,subprocess,time,shutil
from pathlib import Path
import numpy as np
from extract_cantina_assets import export_character,DEFAULT_CACHE


def validate_model(path,slug):
    data=path.read_bytes()
    if len(data)<28 or struct.unpack_from('<4sII',data)!=(b'glTF',2,len(data)):
        raise ValueError('Invalid GLB header')
    size,kind=struct.unpack_from('<I4s',data,12)
    if kind!=b'JSON':raise ValueError('Missing GLB JSON')
    document=json.loads(data[20:20+size]);binary_start=28+size
    if document.get('asset',{}).get('extras',{}).get('sourceBundle','').lower()!=f'char_{slug}_pre'.lower():
        raise ValueError('Model provenance does not match requested native prefab')
    if not document.get('meshes'):raise ValueError('Empty model')
    components={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
    types={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}
    def values(index):
        accessor=document['accessors'][index];view=document['bufferViews'][accessor['bufferView']]
        count=accessor['count']*components[accessor['type']]
        offset=binary_start+view.get('byteOffset',0)+accessor.get('byteOffset',0)
        array=np.frombuffer(data,dtype=types[accessor['componentType']],count=count,offset=offset)
        if not np.isfinite(array).all():raise ValueError('Non-finite geometry or skin data')
        return array.reshape(accessor['count'],-1)
    vertices=0
    for mesh in document['meshes']:
        for primitive in mesh['primitives']:
            attributes=primitive['attributes'];positions=values(attributes['POSITION']);vertices+=len(positions)
            if values(primitive['indices']).max(initial=0)>=len(positions):raise ValueError('Index outside vertex range')
            if 'WEIGHTS_0' in attributes:
                weights=values(attributes['WEIGHTS_0'])
                if weights.shape!=(len(positions),4) or (weights<0).any() or not np.allclose(weights.sum(axis=1),1,atol=.002):
                    raise ValueError('Invalid normalized skin weights')
    for node in document.get('nodes',[]):
        if 'mesh' not in node or 'skin' not in node:continue
        count=len(document['skins'][node['skin']]['joints'])
        for primitive in document['meshes'][node['mesh']]['primitives']:
            joints=values(primitive['attributes']['JOINTS_0'])
            if joints.max(initial=0)>=count:raise ValueError('Skin joint outside native skeleton')
    return dict(bytes=len(data),meshes=len(document['meshes']),vertices=vertices,textures=len(document.get('textures',[])),sha256=hashlib.sha256(data).hexdigest())


def atomic_json(path,value):
    pending=path.with_suffix(path.suffix+'.tmp')
    encoded=json.dumps(value,indent=2);deadline=time.monotonic()+10
    while True:
        try:
            pending.write_text(encoded,encoding='utf-8');pending.replace(path);return
        except PermissionError:
            # Windows HTTP readers/antivirus can temporarily deny replacing an
            # open manifest. Keep the previous complete manifest while retrying.
            if time.monotonic()>=deadline:raise
            time.sleep(.1)


def publish_models(root,models):
    public=root/'dist/character-models';public.mkdir(parents=True,exist_ok=True)
    animation_path=root/'assets/cantina/animation-catalogue.json'
    animations=json.loads(animation_path.read_text()).get('models',{}) if animation_path.exists() else {}
    catalogue={}
    for slug,receipt in models.items():
        filename=slug+'-'+receipt['sha256'][:16]+'.glb';target=public/filename
        if not target.exists():
            source=root/'assets/cantina/avatars'/(slug+'.glb')
            temporary=target.with_suffix('.publishing');shutil.copyfile(source,temporary);temporary.replace(target)
        catalogue[slug]=dict(file=filename,sha256=receipt['sha256'])
        if slug in animations:
            digest=animations[slug]['sha256'];animation_file=f'{slug}-idle-{digest[:16]}.json'
            source=root/'assets/cantina/animations'/(slug+'.json')
            if source.exists() and hashlib.sha256(source.read_bytes()).hexdigest()==digest:
                if not (public/animation_file).exists():shutil.copyfile(source,public/animation_file)
                catalogue[slug]['animation']=dict(file=animation_file,sha256=digest)
    atomic_json(public/'manifest.json',dict(version=1,models=catalogue))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch-size',type=int,default=12)
    parser.add_argument('--build',action='store_true')
    parser.add_argument('--limit',type=int,default=0)
    args=parser.parse_args()
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE
        kernel.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        if not kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x4000):raise OSError('Could not lower exporter priority')
    root=Path(__file__).resolve().parents[1];os.chdir(root)
    catalogue=json.loads(Path('assets/cantina/roster-models.json').read_text(encoding='utf-8'))
    manifest_path=Path('assets/cantina/avatars.json');manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    wanted=list(dict.fromkeys(catalogue['units'].values()))
    priorities=['KYLOREN','THEMANDALORIANBESKARARMOR','BOBAFETT','HAN','R2D2_LEGENDARY','VADER','ZEBS3','GREEDO','OLDBENKENOBI','MACEWINDU','HONDO','MOFFGIDEONS1']
    priority=[catalogue['units'][base] for base in priorities if base in catalogue['units']]
    wanted=list(dict.fromkeys(priority+wanted))
    report=dict(requested=len(wanted),characterDefinitions=len(catalogue['units']),models={},failures={},running=True)
    started=time.monotonic();new=0;since_build=0
    def save():
        manifest['models']=sorted(report['models'])
        manifest['modelSha256']={key:row['sha256'] for key,row in report['models'].items()}
        manifest.update(nativeRig=True,uvOrigin='gltf-upper-left',skinDecoder='unity-5bit-fourth-weight-v2',handednessReflections=1)
        publish_models(root,report['models'])
        atomic_json(manifest_path,manifest)
        report['completed']=len(report['models']);report['elapsedSeconds']=round(time.monotonic()-started,1)
        atomic_json(Path('work/roster-model-extraction-20261212.json'),report)
    def build():
        with Path('work/build-roster-models-20261212.log').open('w',encoding='utf-8') as log:
            staging=root/'work/roster-model-build'
            if not staging.resolve().is_relative_to(root.resolve()):raise ValueError('Build directory outside workspace')
            command=(['cmd.exe','/d','/c','npm'] if os.name=='nt' else ['npm'])+['run','build','--','--outDir','work/roster-model-build','--emptyOutDir']
            environment=dict(os.environ,RAYON_NUM_THREADS='2',TOKIO_WORKER_THREADS='2')
            result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=environment,creationflags=0x20 if os.name=='nt' else 0)
        if result.returncode:raise RuntimeError('Frontend build failed; see build log')
        # Content-hashed assets are copied first; publish index last. Retain
        # older hashes for already-open pages rather than emptying live dist.
        for source in staging.rglob('*'):
            if not source.is_file() or source==staging/'index.html':continue
            target=root/'dist'/source.relative_to(staging)
            if target.exists() and target.stat().st_size==source.stat().st_size:continue
            target.parent.mkdir(parents=True,exist_ok=True)
            temporary=target.with_suffix(target.suffix+'.publishing');shutil.copyfile(source,temporary);temporary.replace(target)
        temporary=root/'dist/index.html.publishing';shutil.copyfile(staging/'index.html',temporary);temporary.replace(root/'dist/index.html')
        print('Published model batch: '+str(len(report['models'])),flush=True)
    # Validate existing exports first so resumed batches retain their availability.
    for slug in wanted:
        path=Path('assets/cantina/avatars')/(slug+'.glb')
        if path.exists():
            try:report['models'][slug]=validate_model(path,slug)
            except Exception:pass
    save()
    if args.build:build()
    for slug in wanted:
        if slug in report['models']:continue
        destination=Path('assets/cantina/avatars')/(slug+'.glb');pending=destination.with_suffix('.pending')
        try:
            export_character(DEFAULT_CACHE,slug,pending)
            receipt=validate_model(pending,slug);pending.replace(destination)
            report['models'][slug]=receipt;new+=1;since_build+=1
            print(f"Validated {len(report['models'])}/{len(wanted)}: {slug}",flush=True)
        except Exception as exc:
            report['failures'][slug]=type(exc).__name__+': '+str(exc)
            print('Failed '+slug+': '+str(exc),flush=True)
        save();gc.collect();time.sleep(.15)
        if since_build>=max(1,args.batch_size):print('Available without rebuild: '+str(len(report['models'])),flush=True);since_build=0
        if args.limit and new>=args.limit:break
    report['running']=False;save()
    if args.build and new:build()
    print(json.dumps({key:report[key] for key in ['requested','completed','failures','elapsedSeconds']}),flush=True)


if __name__=='__main__':main()

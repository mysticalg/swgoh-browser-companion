"""Independent original-vertex/weight/bind-pose numerical evidence, no renderer.
uv run --with numpy python -B tools/cantina_modern_npc_playback_measure.py
"""
import json,math,os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import numpy as np
from cantina_modern_npc_playback_export import ROOT,OUT,WORK,dump,sample

def matrix(t,q,s):
    x,y,z,w=q
    return np.array([[(1-2*(y*y+z*z))*s[0],2*(x*y-z*w)*s[1],2*(x*z+y*w)*s[2],t[0]],
        [2*(x*y+z*w)*s[0],(1-2*(x*x+z*z))*s[1],2*(y*z-x*w)*s[2],t[1]],
        [2*(x*z-y*w)*s[0],2*(y*z+x*w)*s[1],(1-2*(x*x+y*y))*s[2],t[2]], [0,0,0,1]],dtype=float)

def slerp(a,b,t):
    a=np.array(a,dtype=float);b=np.array(b,dtype=float);a/=np.linalg.norm(a);b/=np.linalg.norm(b);dot=float(a@b)
    if dot<0:b=-b;dot=-dot
    if dot>.9995:q=a+(b-a)*t;return q/np.linalg.norm(q)
    angle=math.acos(min(1,dot));return (a*math.sin((1-t)*angle)+b*math.sin(t*angle))/math.sin(angle)

def main():
    spec=json.loads((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes());ns={n['id']:n for n in spec['nodes']};tg={n['transformId']:n['id'] for n in spec['nodes']}
    m=json.loads((OUT/'manifest.json').read_bytes());gold=json.loads((WORK/'native-goldens.json').read_bytes())
    poses=np.frombuffer((OUT/m['b7n5']['poseFile']).read_bytes(),dtype='<f4').reshape(m['b7n5']['frameCount'],len(m['b7n5']['bones']),10)
    def vertices(actor,override):
        r=next(x for x in spec['renderers'] if x['id']==('4479' if actor=='1680' else '4478'));mesh=next(x for x in spec['meshes'] if x['id']==r['mesh']);raw=(ROOT/'assets/cantina-modern'/mesh['path']).read_bytes()
        def att(name):
            a=mesh['attributes'][name];return np.frombuffer(raw,dtype=a['type'],count=a['bytes']//np.dtype(a['type']).itemsize,offset=a['offset']).reshape(a['count'],a['itemSize'])
        p=att('position');p=np.column_stack([p,np.ones(len(p))]);j=att('skinIndex').astype(int);w=att('skinWeight') if 'skinWeight'in mesh['attributes'] else np.ones(j.shape)
        world={}
        def wm(id):
            if id not in world:
                n=ns[id];tr=n['transform'];v=override.get(id)
                local=matrix(v[:3],v[3:7],v[7:]) if v is not None else matrix([tr['m_LocalPosition'][k] for k in 'xyz'],[tr['m_LocalRotation'][k] for k in 'xyzw'],[tr['m_LocalScale'][k] for k in 'xyz'])
                world[id]=wm(n['parentId'])@local if n['parentId'] else local
            return world[id]
        matrices=np.array([wm(tg[bone['m_PathID']])@np.array([[bp[f'e{i}{k}'] for k in range(4)] for i in range(4)]) for bone,bp in zip(r['native']['m_Bones'],mesh['bindPoses'])])
        palette=(matrices[j]*w[:,:,None,None]).sum(1);return np.einsum('nij,nj->ni',palette,p)[:,:3]
    result={};metrics={}
    for actor in ('1680','880'):
        rows=[];all_v=[]
        for step in range(5):
            if actor=='1680':
                g=gold['samples'][step];time=g['input']['time'];override={b['nodeId']:g['selected'][i] for i,b in enumerate(m['b7n5']['bones'])}
            else:
                time=m['gonk']['duration']*step/4;override={}
                for tr in m['gonk']['tracks']:
                    id=tr['nodeId'];v=override.setdefault(id,[*[ns[id]['transform']['m_LocalPosition'][k] for k in 'xyz'],*[ns[id]['transform']['m_LocalRotation'][k] for k in 'xyzw'],*[ns[id]['transform']['m_LocalScale'][k] for k in 'xyz']]);x=[sample(c,time) for c in tr['channels']]
                    if tr['attribute']==2:x=(np.array(x)/np.linalg.norm(x)).tolist()
                    off={1:0,2:3,3:7}[tr['attribute']];v[off:off+len(x)]=x
            v=vertices(actor,override);all_v.append(v);indices=sorted(set([round(i*(len(v)-1)/63) for i in range(64)]+np.argsort(v[:,1])[:16].tolist()))
            rows.append({'time':time,'indices':indices,'verticesNative':v[indices].tolist(),'boundsNative':{'min':v.min(0).tolist(),'max':v.max(0).tolist()},'lowestBodyY':float(v[:,1].min())})
        result[actor]=rows;metrics[actor]={'vertexCount':len(all_v[0]),'firstPoseVsOriginalAuthoredSkinMaxError':float(np.linalg.norm(all_v[0]-vertices(actor,{}),axis=1).max()),'maxQuarterCycleDisplacement':max(float(np.linalg.norm(v-all_v[0],axis=1).max()) for v in all_v[1:]),'endpointSeamVertexDisplacement':float(np.linalg.norm(all_v[-1]-all_v[0],axis=1).max()),'lowestBodyYByQuarter':[r['lowestBodyY'] for r in rows],'contactPolicy':'Measured original mesh; no artificial floor/sole correction'}
    off_errors=[]
    for row in gold['offGrid']:
        i=row['leftFrame'];left,right=poses[i],poses[i+1];mid=(left.astype(float)+right.astype(float))/2
        for j in range(len(mid)):mid[j,3:7]=slerp(left[j,3:7],right[j,3:7],.5)
        predicted={b['nodeId']:mid[j] for j,b in enumerate(m['b7n5']['bones'])}
        actual={b['nodeId']:[*[row['avatar'][b['avatarIndex']]['t'][k] for k in 'xyz'],*[row['avatar'][b['avatarIndex']]['q'][k] for k in 'xyzw'],*[row['avatar'][b['avatarIndex']]['s'][k] for k in 'xyz']] for b in m['b7n5']['bones']}
        error=float(np.linalg.norm(vertices('1680',predicted)-vertices('1680',actual),axis=1).max());off_errors.append({'time':row['input']['time'],'maxSkinVertexErrorNative':error})
    dump(WORK/'skin-goldens.json',{'method':'Independent native source world hierarchy * original inverse binds * original weighted vertices; no b904 runtime or GLB evaluation','actors':result})
    dump(WORK/'measurements.json',{'actors':metrics,'b7n5OffGridInterpolation':off_errors,'maximumOffGridSkinErrorNative':max(x['maxSkinVertexErrorNative'] for x in off_errors)})
    print(json.dumps({'actors':metrics,'maximumOffGridSkinErrorNative':max(x['maxSkinVertexErrorNative'] for x in off_errors)}))

if __name__=='__main__':main()

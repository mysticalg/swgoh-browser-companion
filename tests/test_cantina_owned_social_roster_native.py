"""Additional exact-target native replays and independent original skin bounds."""
from pathlib import Path
import sys,os,json,struct,unittest
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import cantina_owned_social_roster_export as export
from cantina_owned_interactions_native import SocialCPU,pose_input,port_sample
from roster_room_pose_remaining15_native import NativePipeline,normalization_port,matrix_port,bits
from extract_cantina_assets import mesh_arrays
import numpy as np
A=export.OUT;read=export.read;sha=export.sha

class AdditionalNativeProof(unittest.TestCase):
    def test_dependencies_exact_unit_ids_and_honest_rejections(self):
        cat=read(A/'catalogue.json');dependency=cat['dependency'];self.assertEqual(dependency['commit'],'246ec1ecceb5b039806743d864e70c2678173f46')
        for file,field in [('catalogue','catalogueSha256'),('runtime','runtimeSha256'),('nativeSampler','nativeSamplerSha256')]:self.assertEqual(sha((ROOT/dependency[file]).read_bytes()),dependency[field])
        for file,digest in cat['evidence'].items():self.assertEqual(sha((A/file).read_bytes()),digest)
        source_map=read(ROOT/'work/roster-room-source-evidence/primary-6edcebc3/extracted/assets/cantina/roster-models.json')['units']
        for definition,key in cat['unitBindings'].items():self.assertEqual(source_map[definition],key)
        rejected=read(A/'source/rejections.json');basis=read(export.BASE/'catalogue.json')['models']['jediconsular'];source=export.source('jediconsular',basis);self.assertEqual(source['avatar']['m_Avatar']['m_Human']['data']['m_HumanBoneIndex'],[-1]*25);self.assertEqual(export.native.bda.tree_sha(source['avatar']),rejected['consular']['avatarTreeSha256']);self.assertFalse(rejected['consular']['enabled']);self.assertFalse(rejected['mandalorian']['enabled']);self.assertEqual(rejected['mandalorian']['modelSha256'],export.CORRECT_MANDO);self.assertEqual(sha((ROOT/'assets/cantina/mandalorian-locomotion/mandalorian.glb').read_bytes()),export.CORRECT_MANDO);self.assertGreater(rejected['mandalorian']['lowestFootVertexY']['918'][1],.09)
        self.assertFalse((A/'source/clips').exists(),'Original donor clips must be referenced, not duplicated')

    def test_native_target_body_and_local_matrix_replay_at_meaningful_times(self):
        mathcpu=NativePipeline();base=read(export.BASE/'catalogue.json')['models']
        for key,record in read(A/'catalogue.json')['records'].items():
            r=read(A/record['file']);self.assertEqual(sha((A/record['file']).read_bytes()),record['sha256']);self.assertEqual(sha((ROOT/r['modelFile']).read_bytes()),r['modelSha256']);s=export.source(key,base[key]);self.assertEqual(export.native.bda.tree_sha(s['avatar']),r['avatarTreeSha256']);_,doc,_=export.glb(ROOT/r['modelFile']);self.assertEqual(export.node_bindings(s,doc,base[key]),r['exportNodeBindings']);skins,influence,affecting,rigid=export.native.bda.source_skins(s,base[key]);index,avatar_ids=export.native.bda.resolution_index(s,influence,affecting);mapped={}
            for i,crc in enumerate(s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID']):
                if i:
                    entries=list(index[crc].values());self.assertEqual(len(entries),1);mapped[i]=entries[0][0]['transformPathId']
            cpu=SocialCPU();cpu.context(s['avatar']['m_Avatar']);last=None
            for g in read(A/'source'/f'{key}-native-goldens.json'):
                row=r['clips'][g['clipPathId']]
                if last!=g['clipPathId']:
                    clip=read(ROOT/row['sourceClipFile']);self.assertEqual(export.native.bda.tree_sha(clip),row['clipTreeSha256']);cpu.sample_context(clip);last=g['clipPathId']
                values=cpu.dense_sample(g['time']);source_golden=next(x for x in read(ROOT/g['sourceSampleReference']) if x['clipPathId']==g['clipPathId'] and x['time']==g['time']);self.assertEqual(bits(values),bits(source_golden['values']));self.assertEqual(bits(values),bits(port_sample(clip,g['time'])));sample=pose_input(clip,values,g['time']);self.assertEqual(sample,source_golden['input']);pose=cpu.frame(sample,feet_ik=False);self.assertEqual(pose['avatar'],g['avatar']);props={n['transformPathId']:{k:list(v) for k,v in n['restTRS'].items()} for n in r['hierarchy']}
                for i,tid in mapped.items():props[tid]={name:[pose['avatar'][i][p][c] for c in 'xyzw'[:4 if p=='q' else 3]] for name,p in [('position','t'),('quaternion','q'),('scale','s')]}
                for d in sample['direct']:
                    resolved=export.native.bda.resolve_binding(d['binding'],d['value'],s,index,avatar_ids,influence,affecting);self.assertEqual(resolved['status'],'bound');props[resolved['transformPathId']][resolved['property']]=d['value']
                matrices=[]
                for n in r['hierarchy']:
                    p=props[n['transformPathId']];matrix=matrix_port(p['position'],normalization_port(p['quaternion'],mathcpu.epsilon),p['scale'],mathcpu.constants);self.assertEqual(bits(matrix),bits(mathcpu.trs(p['position'],p['quaternion'],p['scale'])['nativeLocalMatrix']));matrices.extend(matrix)
                blob=bytes.fromhex(bits(matrices));self.assertEqual(sha(blob),g['localMatricesSha256']);frame_index=r['clips'][g['clipPathId']]['times'].index(g['time']);width=len(matrices)*4;data=(A/row['file']).read_bytes();self.assertEqual(data[frame_index*width:(frame_index+1)*width],blob)

    def test_every_cycle_against_original_source_skin_and_rigid_weapon_geometry(self):
        basis=read(export.BASE/'catalogue.json')['models']
        for key,record in read(A/'catalogue.json')['records'].items():
            r=read(A/record['file']);s=export.source(key,basis[key]);skinrows,_,_,_=export.native.bda.source_skins(s,basis[key]);M=np.array(r['nativeRootWorldMatrix']).reshape(4,4,order='F');Mi=np.linalg.inv(M);parts=[];byname={p['renderer']:p for p in skinrows}
            for o in s['objects']:
                if o.type.name=='SkinnedMeshRenderer':
                    renderer=o.read();name=renderer.m_GameObject.read().m_Name
                    if name not in byname:continue
                    p,_,_,_,handler=mesh_arrays(renderer.m_Mesh.read());j=np.asarray(handler.m_BoneIndices,dtype=int).reshape(len(p),-1);w=np.asarray(handler.m_BoneWeights).reshape(len(p),-1);bones=byname[name]['bones'];tids=[b['transformPathId'] for b in bones];bp=np.array([b['originalBindMatrix'] for b in bones]).reshape(-1,4,4).transpose(0,2,1);foot=np.array([any(w[i,k]>.1 and any(v in bones[j[i,k]]['name'].lower() for v in ['ankle','ball','toe','foot']) for k in range(4)) for i in range(len(p))]);parts.append(dict(p=np.c_[p,np.ones(len(p))],j=j,w=w,tids=tids,bp=bp,foot=foot,body=True))
                elif o.type.name=='MeshRenderer':
                    renderer=o.read();name=renderer.m_GameObject.read().m_Name
                    if name not in {p['name'] for p in basis[key]['renderers']}:continue
                    go=renderer.m_GameObject.read();meshfilter=next(p.read() for p in go.m_Components if p.deref().type.name=='MeshFilter');p=mesh_arrays(meshfilter.m_Mesh.read())[0];tid=next(t for t,n in s['ids'].items() if n['gameObjectPathId']==str(renderer.m_GameObject.m_PathID));parts.append(dict(p=np.c_[p,np.ones(len(p))],tid=str(tid),body=False))
            for row in r['clips'].values():
                data=(A/row['file']).read_bytes();self.assertEqual(sha(data),row['sha256']);matrices=np.frombuffer(data,dtype='<f4').reshape(row['frameCount'],row['matrixCount'],4,4).transpose(0,1,3,2);self.assertTrue(np.isfinite(matrices).all());self.assertEqual(row['scalarMaxUlpError'],0);self.assertEqual(row['sampleHz'],120);self.assertEqual(row['times'][-1],row['duration']);self.assertTrue(np.array_equal(matrices[:,0],np.repeat(matrices[0:1,0],len(matrices),axis=0)),'Outer root must not acquire navigation travel')
                mn=np.full(3,np.inf);mx=-mn;propmin=np.full(3,np.inf);propmax=-propmin;feet=[np.inf,-np.inf];frame_records={f['index']:f for f in row['frames']}
                for fi,local in enumerate(matrices):
                    worlds={}
                    for index,n in enumerate(r['hierarchy']):worlds[n['transformPathId']]=worlds[n['parentTransformPathId']]@local[index] if n['parentTransformPathId'] in worlds else local[index].astype(float)
                    for part in parts:
                        if part['body']:
                            bm=np.array([Mi@worlds[t] for t in part['tids']])@part['bp'];weighted=np.sum(bm[part['j']]*part['w'][:,:,None,None],axis=1);points=np.einsum('vij,vj->vi',weighted,part['p'])[:,:3]
                            if part['foot'].any():sole=float(points[part['foot'],1].min());feet=[min(feet[0],sole),max(feet[1],sole)]
                        else:points=(part['p']@(Mi@worlds[part['tid']]).T)[:,:3]
                        points[:,2]*=-1;lo=points.min(0);hi=points.max(0);mn=np.minimum(mn,lo);mx=np.maximum(mx,hi)
                        if not part['body']:propmin=np.minimum(propmin,lo);propmax=np.maximum(propmax,hi)
                np.testing.assert_allclose(mn,row['bounds']['min'],atol=3e-6,rtol=0);np.testing.assert_allclose(mx,row['bounds']['max'],atol=3e-6,rtol=0);np.testing.assert_allclose(feet,row['lowestFootVertexY'],atol=3e-6,rtol=0);np.testing.assert_allclose(propmin,row['heldObjectBounds']['min'],atol=3e-6,rtol=0);np.testing.assert_allclose(propmax,row['heldObjectBounds']['max'],atol=3e-6,rtol=0)

if __name__=='__main__':unittest.main()

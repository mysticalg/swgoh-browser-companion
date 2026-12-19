"""Independent installed-native replay of exact source/target receipts."""
import sys,os,json,struct,unittest,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
from cantina_owned_interactions_native import SocialCPU,port_sample,pose_input
from cantina_owned_interactions_export import OUT,BASE,read,bda,node_bindings,glb
from roster_room_pose_remaining15_native import NativePipeline,bits,normalization_port,matrix_port,ENGINE_SHA

class NativeSocialProof(unittest.TestCase):
    def test_original_sparse_sampler_all_17_including_rewinds(self):
        cpu=SocialCPU();discovery=read(OUT/'source/discovery.json');self.assertEqual(len(discovery['clips']),17)
        for meta in discovery['clips'].values():
            clip=read(OUT/'source/clips'/f"{meta['name']}.json");self.assertEqual(bda.tree_sha(clip),meta['treeSha256']);cpu.sample_context(clip)
            duration=clip['m_MuscleClip']['m_StopTime']
            for time in [0,.001,.125,.33333334,duration*.4,duration,duration*.1,0]:self.assertEqual(bits(cpu.dense_sample(time)),bits(port_sample(clip,time)),(meta['name'],time))

    def test_both_exact_target_avatars_bindings_and_native_pose_matrices(self):
        catalogue=read(OUT/'catalogue.json');basis_all=read(BASE/'catalogue.json')['models'];mathcpu=NativePipeline()
        for key,record in catalogue['records'].items():
            receipt=read(OUT/record['file']);self.assertEqual(bda.sha((OUT/record['file']).read_bytes()),record['sha256']);basis=basis_all[key];s=bda.source(basis);self.assertEqual(bda.tree_sha(s['avatar']),record['avatarTreeSha256']);self.assertEqual(bda.sha((BASE/'poses'/f'{key}.json').read_bytes()),record['sourceSkinReceiptSha256'])
            _,doc,_=glb(ROOT/'assets/cantina/avatars'/f'{key}.glb');self.assertEqual(node_bindings(s,doc,basis),receipt['exportNodeBindings']);skins,influence,affecting,rigid=bda.source_skins(s,basis);index,avatar_ids=bda.resolution_index(s,influence,affecting);av=s['avatar']['m_Avatar'];mapped={}
            for i,crc in enumerate(av['m_AvatarSkeleton']['data']['m_ID']):
                if i:
                    candidates=list(index[crc].values());self.assertEqual(len(candidates),1);mapped[i]=candidates[0][0]['transformPathId']
            cpu=SocialCPU();cpu.context(av);goldens=read(OUT/'source'/f'{key}-native-goldens.json');last=None
            for g in goldens:
                clipid=g['clipPathId'];cliprow=receipt['clips'][clipid]
                if last!=clipid:
                    clip=read(OUT/'source/clips'/f"{cliprow['name']}.json");self.assertEqual(bda.tree_sha(clip),cliprow['clipTreeSha256']);cpu.sample_context(clip);last=clipid
                values=cpu.dense_sample(g['time']);self.assertEqual(bits(values),bits(g['values']));sample=pose_input(clip,values,g['time']);self.assertEqual(sample,g['input']);pose=cpu.frame(sample,feet_ik=False);self.assertEqual(pose['avatar'],g['avatar']);props={r['transformPathId']:{k:list(v) for k,v in r['restTRS'].items()} for r in receipt['hierarchy']}
                for i,tid in mapped.items():props[tid]={name:[pose['avatar'][i][p][c] for c in 'xyzw'[:4 if p=='q' else 3]] for name,p in [('position','t'),('quaternion','q'),('scale','s')]}
                for d in sample['direct']:
                    target=bda.resolve_binding(d['binding'],d['value'],s,index,avatar_ids,influence,affecting);self.assertEqual(target['status'],'bound');props[target['transformPathId']][target['property']]=d['value']
                matrices=[]
                for r in receipt['hierarchy']:
                    p=props[r['transformPathId']];m=matrix_port(p['position'],normalization_port(p['quaternion'],mathcpu.epsilon),p['scale'],mathcpu.constants);native=mathcpu.trs(p['position'],p['quaternion'],p['scale']);self.assertEqual(bits(m),bits(native['nativeLocalMatrix']));matrices.extend(m)
                blob=bytes.fromhex(bits(matrices));self.assertEqual(hashlib.sha256(blob).hexdigest(),g['localMatricesSha256']);fi=cliprow['times'].index(g['time']);width=len(matrices)*4;binary=(OUT/cliprow['file']).read_bytes();self.assertEqual(binary[fi*width:(fi+1)*width],blob)
            for cliprow in receipt['clips'].values():
                binary=(OUT/cliprow['file']).read_bytes();self.assertEqual(bda.sha(binary),cliprow['sha256']);self.assertEqual(len(binary),cliprow['frameCount']*cliprow['matrixCount']*64);self.assertEqual(cliprow['scalarMaxUlpError'],0);self.assertGreater(cliprow['scalarComparisons'],90000)
            self.assertLess(receipt['originalSkinRestorationMaxCoordinateError'],3e-6)

    def test_original_controller_roles_and_donor_contact_are_separate_from_app_policy(self):
        d=read(OUT/'source/discovery.json');controller=read(OUT/'source/controllers/hmn_cantinapatron_universal_ctrl.json');self.assertEqual(bda.tree_sha(controller),d['controllers'][0]['treeSha256']);states=controller['m_Controller']['m_StateMachineArray'][0]['data']['m_StateConstantArray']
        for i,id in [(8,912),(9,913),(19,914),(10,918)]:
            state=states[i]['data'];self.assertFalse(state['m_IKOnFeet']);self.assertEqual(state['m_Speed'],1);leaf=state['m_BlendTreeConstantArray'][0]['data']['m_NodeArray'][0]['data'];self.assertEqual(controller['m_AnimationClips'][leaf['m_ClipID']]['m_PathID'],id)
        donor=read(OUT/'source/donor-contact.json');self.assertEqual(donor['assetSha256'],d['assetSha256']);male=donor['records'][1];self.assertLess(male['soleRange'][0],-.04);self.assertEqual(len(male['samples']),742);vader=read(OUT/'vader.json')['clips']['918'];self.assertGreater(vader['lowestFootVertexY'][0],male['soleRange'][0]);self.assertGreater(vader['heldObjectBounds']['min'][1],.85)

if __name__=='__main__':unittest.main()

"""Focused own-source identity, bindings and original offline Animator checks."""
import hashlib,json,math,struct,subprocess,sys,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from cantina_modern_npc_playback_oracle import AnimatorCPU,ENGINE,ENGINE_HASH
from cantina_modern_npc_playback_export import source_input,clip_channels

class OwnNpcSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads((ROOT/'assets/cantina-modern-npc-playback/manifest.json').read_bytes())
        cls.spec=json.loads((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes())
        cls.records={r['id']:r for r in json.loads((ROOT/'assets/cantina-modern/native-animation.json').read_bytes())}

    def test_exact_original_sources_own_controller_and_avatar(self):
        m=self.manifest
        self.assertEqual(hashlib.sha256(ENGINE.read_bytes()).hexdigest(),ENGINE_HASH)
        import pefile
        mapped=pefile.PE(data=ENGINE.read_bytes(),fast_load=True).get_memory_mapped_image()
        entry=json.loads((ROOT/'work/cantina-modern-npc-playback/native-entry-evidence.json').read_bytes())
        for span in entry['excerpts']:
            begin=int(span['rva'],16);raw=mapped[begin:begin+span['bytes']]
            self.assertEqual(raw.hex(),span['bytesHex']);self.assertEqual(hashlib.sha256(raw).hexdigest(),span['sha256'])
        for helper in m['sourceHelpers']:
            raw=subprocess.check_output(['git','-C','C:/Users/drhoo/Documents/Codex/2026-12-12/swgoh-cantina-patrons','show',helper['commit']+':'+helper['path']])
            self.assertEqual(hashlib.sha256(raw).hexdigest(),helper['sha256'])
        for source in m['sources']:
            self.assertEqual(hashlib.sha256((ROOT/'assets/cantina-modern'/source['originalSerializedPath']).read_bytes()).hexdigest(),source['sha256'])
        for actor in ('b7n5','gonk'):
            a=m[actor];ctrl=self.records[a['controllerId']]['native'];sm=ctrl['m_Controller']['m_StateMachineArray'][0]['data'];state=sm['m_StateConstantArray'][sm['m_DefaultState']]['data']
            index=state['m_BlendTreeConstantArray'][0]['data']['m_NodeArray'][0]['data']['m_ClipID']
            self.assertEqual(ctrl['m_AnimationClips'][index]['m_PathID'],a['clipId'].split(':')[1]);self.assertEqual(state['m_TransitionConstantArray'],[])
            self.assertEqual(state['m_IKOnFeet'],a['feetIK']);self.assertEqual(state['m_Speed'],1)
            animator=next(e['data'] for e in self.spec['extras'] if e['type']=='Animator' and e['data']['m_GameObject']['m_PathID']==a['actorNodeId'])
            self.assertFalse(animator['m_ApplyRootMotion']);self.assertEqual(animator['m_Avatar']['m_PathID'],a['avatarId'].split(':')[1])

    def test_original_cpu_reproduces_selected_native_frames(self):
        records=self.records;cpu=AnimatorCPU();cpu.context(records['sharedassets2.assets:437']['native']['m_Avatar'])
        golden=json.loads((ROOT/'work/cantina-modern-npc-playback/native-goldens.json').read_bytes())
        for row in golden['samples']:
            actual=cpu.frame(row['input'],feet_ik=False)['avatar'];expected=row['output']['avatar']
            error=max(abs(actual[i][k][axis]-expected[i][k][axis]) for i in range(len(actual)) for k in ('t','q','s') for axis in actual[i][k])
            self.assertLess(error,1e-7)
        repeated=cpu.frame(golden['samples'][0]['input'],feet_ik=False)['avatar']
        self.assertEqual(repeated,golden['samples'][0]['output']['avatar'])
        names=json.loads((ROOT/'work/cantina-modern-npc-playback/binding-names.json').read_bytes());clip=records['sharedassets2.assets:424']['native']
        for t,key in ((0,'m_StartX'),(self.manifest['b7n5']['duration'],'m_StopX')):
            q=source_input(clip,names,t)['body']['q'];self.assertLess(max(abs(q[a]-clip['m_MuscleClip'][key]['q'][a]) for a in 'xyzw'),2e-7)

    def test_gonk_18_bindings_cover_every_actual_skin_bone_unbound_paths_are_not_retargeted(self):
        m=self.manifest;avatar=self.records['sharedassets2.assets:441']['native'];tos=dict(avatar['m_TOS']);paths=set(tos)
        self.assertEqual(avatar['m_Avatar']['m_Human']['data']['m_Skeleton']['data']['m_Node'],[])
        self.assertTrue(set(m['gonk']['unboundHashes']).isdisjoint(paths));self.assertEqual(len(m['gonk']['tracks']),18)
        for tr in m['gonk']['tracks']:self.assertEqual(zlib.crc32(tr['path'].encode()),tr['pathHash'])
        ids={n['transformId']:n['id'] for n in self.spec['nodes']};skin=next(r for r in self.spec['renderers'] if r['id']=='4478')
        covered={tr['nodeId'] for tr in m['gonk']['tracks']}
        self.assertTrue({ids[b['m_PathID']] for b in skin['native']['m_Bones']}.issubset(covered))
        self.assertEqual(len(m['gonk']['unboundTransformRecords']),6)
        source=clip_channels(self.records['sharedassets2.assets:434']['native'])
        for tr in m['gonk']['tracks']:self.assertEqual(tr['channels'],source[tr['scalarOffset']:tr['scalarOffset']+len(tr['channels'])])

    def test_interpolation_contact_and_seam_are_measured_not_corrected(self):
        evidence=json.loads((ROOT/'work/cantina-modern-npc-playback/measurements.json').read_bytes())
        self.assertLess(evidence['maximumOffGridSkinErrorNative'],1e-5)
        for actor in ('1680','880'):
            row=evidence['actors'][actor];self.assertGreater(row['maxQuarterCycleDisplacement'],.01)
            self.assertGreater(row['endpointSeamVertexDisplacement'],.001)
            self.assertTrue(all(math.isfinite(v) for v in row['lowestBodyYByQuarter']))
            self.assertLess(max(abs(v) for v in row['lowestBodyYByQuarter']),.03)
        self.assertEqual(set(self.manifest['actorNodeIds']),{'1680','880'})

if __name__=='__main__':unittest.main()

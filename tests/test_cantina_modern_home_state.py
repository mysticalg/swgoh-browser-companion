import hashlib,json,struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from cantina_modern_home_state_probe import NativePE,Metadata
from cantina_modern_home_state_export import original_numeric

class HomeStateEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=json.loads((ROOT/'assets/cantina-modern-home-state/catalogue.json').read_bytes());cls.p=NativePE(unwind=False)
    def test_original_sources_native_spans_defaults_and_type_identity(self):
        c=self.c;p=self.p;m=Metadata()
        for r in c['sources']+[{'path':c['rig']['cachePath'],'sha256':c['rig']['cacheSha256']},{'path':c['uiParents']['cachePath'],'sha256':c['uiParents']['cacheSha256']}]:self.assertEqual(hashlib.sha256(Path(r['path']).read_bytes()).hexdigest(),r['sha256'])
        for r in c['constructorDefaults'].values():
            lit=r['literal'];raw=bytes.fromhex(lit['utf8Hex']);self.assertEqual(m.raw[lit['metadataByteOffset']:lit['metadataByteOffset']+len(raw)],raw)
            value=struct.unpack('<Q',p.read(int(lit['slotRva'],16),8))[0];self.assertEqual(hex(value),lit['encodedUsage'])
        value=struct.unpack('<Q',p.read(0x5862770,8))[0];index=(value&0x1fffffff)>>1;typ=m.type(14007)
        self.assertEqual(struct.unpack_from('<I',m.raw,m.s[19][0]+14007*82+8)[0],index);self.assertEqual((typ['namespace'],typ['name']),('RC','SceneResourceHandle'))
        players={'GameAssembly.dll':p,'UnityPlayer.dll':NativePE('UnityPlayer.dll',unwind=False)}
        for file in (ROOT/'work/cantina-modern-home-state/native').glob('*.json'):
            r=json.loads(file.read_bytes());a,b=int(r['beginRva'],16),int(r['endRva'],16);source=players[Path(r['sourcePath']).name];self.assertEqual(hashlib.sha256(source.read(a,b-a)).hexdigest(),r['spanSha256'],file.name)
    def test_exact_native_yaw_and_queue_comparator(self):
        self.assertEqual(original_numeric(self.p),self.c['nativeNumericalChecks'])
        self.assertEqual([r['result'] for r in self.c['nativeNumericalChecks']['priorityComparator']],[-1,1,1,-1])
    def test_rig_equivalence_timeline_identity_and_scene_fog_source(self):
        c=self.c;spec=json.loads((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes());rig=c['rig']['records']
        for type in ['Camera','EnvironmentArcCameraController','CinemachineBrain']:
            a=next(x['data'] for x in rig if x['type']==type or x.get('script')==type);b=next(x['data'] for x in spec['cameraRig'] if x.get('type')==type or x.get('script')==type)
            for key in (['field of view','m_HDR'] if type=='Camera' else ['_minYaw','_maxYaw','_autoRotateTime'] if type=='EnvironmentArcCameraController' else ['m_UpdateMethod','m_DefaultBlend']):self.assertEqual(a[key],b[key])
        self.assertEqual(c['timeline']['name'],'holotable_scavenger_timeline');self.assertEqual(len(c['timeline']['rootTracks']),11);self.assertTrue(all('Cinemachine' not in r['class'] for r in c['timeline']['rootTracks']))
        fog=c['environmentPolicy']['profiles']['scene-authored'];rs=spec['settings']['RenderSettings'];self.assertEqual((fog['start'],fog['end']),(rs['m_LinearFogStart'],rs['m_LinearFogEnd']))
        self.assertFalse(c['environmentPolicy']['sceneBranchCallsEnvironmentApplyFog']);self.assertEqual(c['constructorDefaults']['HomeBaseTableLayout']['literal']['value'],'prefab.rotation_camera_rig')

    def test_output_source_format_branch_and_original_enum(self):
        from cantina_modern_home_state_output import numeric
        c=json.loads((ROOT/'assets/cantina-modern-home-state/output-boundary.json').read_bytes());p=NativePE('UnityPlayer.dll',unwind=False);m=Metadata()
        self.assertEqual(numeric(p),c['nativeNumeric']);self.assertEqual([x['nativeTargetFormatField78'] for x in c['nativeNumeric']['cases']],[8,4])
        for row in c['graphicsFormatEnum'].values():self.assertEqual(m.raw[row['metadataByteOffset']:row['metadataByteOffset']+1].hex(),row['byteHex'])
        for row in c['d3d11FormatTable']:self.assertEqual(p.read(int(row['tableRva'],16),16).hex(),row['bytesHex'])
        self.assertEqual(p.read(0x60de0,3).hex(),'32c0c3')
        for row in c['icallArrays']['selected']:
            self.assertEqual(struct.unpack('<Q',p.read(int(row['functionPointerRva'],16),8))[0]-p.base,int(row['functionRva'],16))
        import UnityPy
        o=next(x for x in UnityPy.load(c['graphicsSettings']['sourcePath']).objects if x.type.name=='GraphicsSettings')
        self.assertEqual(hashlib.sha256(o.get_raw_data()).hexdigest(),c['graphicsSettings']['objectSha256'])
        self.assertEqual(c['graphicsSettings']['selected']['m_CustomRenderPipeline']['m_PathID'],0)

if __name__=='__main__':unittest.main()

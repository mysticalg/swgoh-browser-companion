import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest

PATH=Path(__file__).resolve().parents[1]/'tools/build_private_backend_update.py'
SPEC=importlib.util.spec_from_file_location('backend_update',PATH)
u=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(u)


class BackendUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.source=self.root/'source';self.source.mkdir();helper=self.source/'helper';helper.mkdir()
        self.old={'helper/server.py':b'VERSION=1\n','helper/protocol.py':b'VALUE=1\n','helper/session_store.py':b'VALUE=1\n','helper/currency-ids.json':b'{"GRIND":1}'}
        for name,raw in self.old.items():(self.source/name).write_bytes(raw)
        sealed=self.source/'work/private-deployment/previous-380-source-sealed';sealed.mkdir(parents=True)
        (sealed/'bundle-files.json').write_bytes(u.canonical({'app/'+n:u.sha(b) for n,b in self.old.items()}));(sealed/'bundle.json').write_bytes(u.canonical({'sha256':u.PARENT}))
        (helper/'server.py').write_bytes(b'VERSION=2\n');(helper/'new_safe.py').write_bytes(b'NEW=True\n')
        self.out=self.root/'package';self.receipt=u.build(self.source,self.out,expected_helper_sha256=u.helper_source(self.source)[2],index_sha256=u.sha(b'current frontend'))
        self.files=u.verify_package(self.out/'helper-update.tar.gz',self.out/'receipt.json',u.sha((self.out/'receipt.json').read_bytes()))[1]
        self.base=self.root/'managed';self.parent=self.base/'releases'/u.PARENT;(self.parent/'app/helper').mkdir(parents=True)
        (self.parent/'app/dist/assets').mkdir(parents=True);(self.parent/'app/assets').mkdir()
        (self.parent/'app/dist/index.html').write_bytes(b'current frontend')
        for i in range(3):(self.parent/'app/dist/assets'/f'published-{i}.bin').write_bytes(str(i).encode())
        for name,raw in self.old.items():(self.parent/'app'/name).write_bytes(raw)
        (self.parent/'.bundle-sha256').write_bytes((u.PARENT+'\n').encode());(self.parent/'requirements.txt').write_bytes(b'same venv\n');(self.parent/'venv/bin').mkdir(parents=True);(self.parent/'venv/bin/python').write_bytes(b'existing interpreter')
        self.data=self.root/'private-data';(self.data/'state/sessions').mkdir(parents=True);(self.data/'keys').mkdir()
        for i in range(8):(self.data/'state/sessions'/('%064x'%i+'.session')).write_bytes(b'SWGS\x01encrypted-fixture-'+str(i).encode())
        (self.data/'keys/sessions.key').write_bytes(b'untouched-key-fixture');(self.data/'state/history.jsonl').write_bytes(b'confirmed history\n')
        self.hold=u.canonical({'requested':True,'requestedAt':1700000000});(self.data/'state/maintenance.json').write_bytes(self.hold)
        self.config=self.root/'private-config';self.config.mkdir();(self.config/'browser-access-mode.json').write_bytes(u.canonical({'schema':1,'mode':'open'}));(self.config/'frontend-overrides.json').write_bytes(u.canonical({'schema':1,'added':977}));(self.config/'service.env').write_bytes(b'existing private env fixture')
        self.status={'busy':False,'connected':False,'multiRun':{'running':False},'operationProgress':None,'linkStatus':None,'liveControls':{'commands':[]},'savedAccounts':[{}]*8,'maintenance':{'requested':True,'requestedAt':1700000000}}

    def stage(self,**kw):
        return u.stage_clone(self.base,self.data,self.config,self.receipt,self.files,self.status,service_stopped=kw.pop('service_stopped',True),expected_maintenance_sha256=kw.pop('expected_maintenance_sha256',u.sha(self.hold)),**kw)

    def test_package_is_full_hash_pinned_helper_only_and_delta_is_exact(self):
        self.assertEqual(self.receipt['delta']['changed'],['helper/server.py']);self.assertEqual(self.receipt['delta']['added'],['helper/new_safe.py'])
        self.assertFalse(self.receipt['containsFrontend']);self.assertFalse(self.receipt['containsSessions']);self.assertEqual(len(self.receipt['files']),5)
        with tarfile.open(self.out/'helper-update.tar.gz') as t:self.assertTrue(all(m.name.startswith('helper/') and m.isfile() for m in t))

    def test_clone_preserves_all_frontend_assets_old_helper_venv_and_eight_private_records(self):
        for i in range(3,977):(self.parent/'app/dist/assets'/f'published-{i}.bin').write_bytes(str(i).encode())
        before=u._tree(self.parent);private=u._tree(self.data);config=u._tree(self.config);result=self.stage();new=self.base/'releases'/result['release']
        self.assertEqual(u._tree(self.parent),before);self.assertEqual(u._tree(self.data),private);self.assertEqual(u._tree(self.config),config)
        self.assertEqual(len(list((new/'app/dist/assets').iterdir())),977);self.assertEqual((new/'app/dist/index.html').read_bytes(),b'current frontend')
        self.assertEqual((new/'app/helper/server.py').read_bytes(),b'VERSION=2\n');self.assertEqual((self.parent/'app/helper/server.py').read_bytes(),b'VERSION=1\n')
        self.assertNotEqual((new/'app/helper/server.py').stat().st_ino,(self.parent/'app/helper/server.py').stat().st_ino)
        self.assertEqual((new/'app/helper/protocol.py').stat().st_ino,(self.parent/'app/helper/protocol.py').stat().st_ino)
        self.assertEqual((new/'venv/bin/python').stat().st_ino,(self.parent/'venv/bin/python').stat().st_ino)
        self.assertEqual(result['protected']['encryptedSessionRecords'],8);self.assertEqual((new/'.bundle-sha256').read_text().strip(),u.PARENT)

    def test_busy_connected_commands_hold_and_stop_guards_reject_without_staging(self):
        for patch in [{'busy':True},{'connected':True},{'multiRun':{'running':True}},{'maintenance':{'requested':False}},
                      {'liveControls':{'commands':[{'status':'queued'}]}},{'liveControls':None},{'savedAccounts':[]},{'jobControl':{'id':'active'}}]:
            status=dict(self.status,**patch)
            with self.assertRaises(u.UpdateError):u.stage_clone(self.base,self.data,self.config,self.receipt,self.files,status,service_stopped=True,expected_maintenance_sha256=u.sha(self.hold))
        with self.assertRaises(u.UpdateError):self.stage(service_stopped=False)
        with self.assertRaises(u.UpdateError):self.stage(expected_maintenance_sha256='0'*64)
        self.assertEqual([p.name for p in (self.base/'releases').iterdir()],[u.PARENT])

    def test_frontend_marker_and_vault_drift_are_not_overwritten(self):
        index=self.parent/'app/dist/index.html';index.write_bytes(b'changed frontend')
        with self.assertRaises(u.UpdateError):self.stage()
        index.write_bytes(b'current frontend');(self.config/'browser-access-mode.json').write_bytes(b'{"schema":1,"mode":"basic"}')
        with self.assertRaises(u.UpdateError):self.stage()

    def test_secret_records_unknown_files_links_and_malicious_paths_are_rejected(self):
        for name in ['../helper/a.py','helper/../../x.py','helper/keys.pem','helper/state.json','helper/a.pyc','helper/sub/module.py']:
            with self.assertRaises(u.UpdateError):u.name_ok(name)
        with self.assertRaises(u.UpdateError):u.validate_data('helper/currency-ids.json',b'{"authId":"never-package"}')
        with self.assertRaises(u.UpdateError):u.validate_data('helper/promotion-shard-costs.json',b'{"sessions":[{}]}')
        with self.assertRaises(u.UpdateError):u.build(self.source,self.root/'wrong',expected_helper_sha256='0'*64)

    def test_tampered_archive_receipt_and_staged_frontend_fail_before_switch(self):
        raw=(self.out/'receipt.json').read_bytes()
        with self.assertRaises(u.UpdateError):u.verify_package(self.out/'helper-update.tar.gz',self.out/'receipt.json','0'*64)
        (self.out/'helper-update.tar.gz').write_bytes(b'bad')
        with self.assertRaises(u.UpdateError):u.verify_package(self.out/'helper-update.tar.gz',self.out/'receipt.json',u.sha(raw))
        result=self.stage();new=self.base/'releases'/result['release'];(new/'app/dist/index.html').unlink();(new/'app/dist/index.html').write_bytes(b'new drift')
        with self.assertRaises(u.UpdateError):u.activate(self.base,self.data,self.config,result,self.status,service_stopped=True)

    def test_atomic_current_switch_and_rollback_do_not_restore_or_modify_private_data(self):
        if os.name=='nt':self.skipTest('Atomic replacement of directory symlinks is a POSIX deployment primitive; run this fixture on Linux before cutover')
        try:(self.base/'current').symlink_to(self.parent,target_is_directory=True)
        except OSError:self.skipTest('Directory symlink permission unavailable on this Windows account')
        result=self.stage();private=u._tree(self.data);config=u._tree(self.config)
        u.activate(self.base,self.data,self.config,result,self.status,service_stopped=True)
        self.assertEqual((self.base/'current').resolve().name,result['release'])
        u.rollback(self.base,self.data,self.config,result,service_stopped=True)
        self.assertEqual((self.base/'current').resolve(),self.parent);self.assertEqual(u._tree(self.data),private);self.assertEqual(u._tree(self.config),config)
        with self.assertRaises(u.UpdateError):u.activate(self.base,self.data,self.config,result,self.status,service_stopped=False)

    def test_escaping_source_symlink_is_never_cloned(self):
        try:(self.parent/'app/escape').symlink_to(self.data,target_is_directory=True)
        except OSError:self.skipTest('Directory symlink permission unavailable on this Windows account')
        with self.assertRaises(u.UpdateError):self.stage()
        self.assertFalse(any(p.name.startswith('.backend-stage-') for p in (self.base/'releases').iterdir()))

    def test_original_internal_venv_lib64_link_is_retained(self):
        (self.parent/'venv/lib').mkdir()
        try:(self.parent/'venv/lib64').symlink_to('lib',target_is_directory=True)
        except OSError:self.skipTest('Directory symlink permission unavailable')
        result=self.stage();new=self.base/'releases'/result['release']
        self.assertEqual(os.readlink(new/'venv/lib64'),'lib')
        self.assertEqual((new/'venv/lib64').resolve(),new/'venv/lib')
        self.assertEqual(os.readlink(self.parent/'venv/lib64'),'lib')

    def generation_two(self):
        gac=('grand_arena.py','grand_arena_quests.py','gac_quest_reconcile.py')
        for name in gac:(self.source/'helper'/name).write_bytes(b'VERSION=1\n')
        self.receipt=u.build(self.source,self.out,expected_helper_sha256=u.helper_source(self.source)[2],index_sha256=u.sha(b'current frontend'))
        self.files=u.verify_package(self.out/'helper-update.tar.gz',self.out/'receipt.json',u.file_sha(self.out/'receipt.json'))[1]
        first=self.stage();parent=self.base/'releases'/first['release']
        # Model the real atomic additive frontend update on the generated parent.
        u._atomic(parent/'app/dist/index.html',b'new published frontend',mode=0o644)
        (parent/'app/dist/assets/next-immutable.js').write_bytes(b'published immutable asset')
        marker={'schema':1,'kind':'additive-private-frontend','release':first['release'],'indexAfterSha256':u.sha(b'new published frontend'),'helperRestarted':False,'serverConfigurationChanged':False}
        u._atomic(self.config/'frontend-overrides.json',u.canonical(marker),mode=0o600)
        for name in gac:(self.source/'helper'/name).write_bytes(b'VERSION=2\n')
        evidence=self.root/'baseline-evidence';evidence.mkdir()
        prior=evidence/'prior-receipt.json';prior.write_bytes((self.out/'receipt.json').read_bytes())
        comp=evidence/'composition.json';comp.write_bytes((parent/'.backend-update.json').read_bytes())
        override=evidence/'frontend.json';override.write_bytes((self.config/'frontend-overrides.json').read_bytes())
        args={'parent':first['release'],'index_sha256':u.sha(b'new published frontend'),'baseline_receipt':prior,'baseline_receipt_sha256':u.file_sha(prior),'parent_composition':comp,'parent_composition_sha256':u.file_sha(comp),'frontend_override':override,'frontend_override_sha256':u.file_sha(override)}
        output=self.root/'second-package'
        second=u.build(self.source,output,expected_helper_sha256=u.helper_source(self.source)[2],**args)
        files=u.verify_package(output/'helper-update.tar.gz',output/'receipt.json',u.file_sha(output/'receipt.json'))[1]
        return first,parent,args,output,second,files

    def test_second_generation_exact_three_gac_changes_preserves_frontend_and_original_bundle(self):
        first,parent,args,output,second,files=self.generation_two()
        self.assertEqual(second['schema'],2);self.assertEqual(second['parentRelease'],first['release'])
        self.assertEqual(second['delta']['changed'],['helper/gac_quest_reconcile.py','helper/grand_arena.py','helper/grand_arena_quests.py'])
        self.assertEqual(second['delta']['added'],[]);self.assertEqual(second['delta']['removed'],[])
        old=u._tree(self.parent);before=u._tree(parent);private=u._tree(self.data);config=u._tree(self.config)
        new=u.stage_clone(self.base,self.data,self.config,second,files,self.status,service_stopped=True,expected_maintenance_sha256=u.sha(self.hold))
        child=self.base/'releases'/new['release'];u.composition_identity(new,new['release'])
        self.assertEqual(new['schema'],2);self.assertEqual((child/'.bundle-sha256').read_bytes(),(self.parent/'.bundle-sha256').read_bytes())
        self.assertEqual(new['baseBundleSha256'],u.PARENT)
        self.assertEqual((child/'app/dist/index.html').read_bytes(),b'new published frontend')
        self.assertEqual((child/'app/dist/assets/next-immutable.js').read_bytes(),b'published immutable asset')
        self.assertEqual(u._tree(parent),before);self.assertEqual(u._tree(self.parent),old);self.assertEqual(u._tree(self.data),private);self.assertEqual(u._tree(self.config),config)
        self.assertEqual((child/'app/helper/server.py').stat().st_ino,(parent/'app/helper/server.py').stat().st_ino)
        self.assertNotEqual((child/'app/helper/grand_arena.py').stat().st_ino,(parent/'app/helper/grand_arena.py').stat().st_ino)
        self.assertNotEqual((child/'.backend-update.json').stat().st_ino,(parent/'.backend-update.json').stat().st_ino)
        self.assertEqual(second['generatedBaseline']['parentCompositionSha256'],u.file_sha(parent/'.backend-update.json'))

    def test_generated_baseline_rejects_missing_or_forged_evidence_and_reused_output(self):
        first,parent,args,output,second,files=self.generation_two()
        def build(**changes):return u.build(self.source,self.root/'rejected-package',expected_helper_sha256=u.helper_source(self.source)[2],**dict(args,**changes))
        for changes in ({'parent_composition_sha256':'0'*64},{'frontend_override_sha256':'0'*64},{'baseline_receipt':None},{'parent':'f'*64},{'index_sha256':u.sha(b'unrelated frontend')}):
            with self.assertRaises(u.UpdateError):build(**changes)
        fake=json.loads(args['parent_composition'].read_bytes());fake['sameVerifiedLogicalTree']=True;fake['release']='f'*64
        bad=self.root/'forged-composition.json';bad.write_bytes(u.canonical(fake))
        with self.assertRaises(u.UpdateError):build(parent='f'*64,parent_composition=bad,parent_composition_sha256=u.file_sha(bad))
        with self.assertRaises(u.UpdateError):u.build(self.source,args['baseline_receipt'].parent,expected_helper_sha256=u.helper_source(self.source)[2],**args)
        with self.assertRaises(u.UpdateError):u.build(self.source,self.root/'no-evidence',expected_helper_sha256=u.helper_source(self.source)[2],parent=first['release'],index_sha256=args['index_sha256'])

    def test_generated_parent_actual_helper_composition_and_override_drift_fail_before_clone(self):
        first,parent,args,output,second,files=self.generation_two()
        u.validate_generated_parent(parent,self.config,second)
        paths=(parent/'app/helper/grand_arena.py',parent/'.backend-update.json',self.config/'frontend-overrides.json')
        for target in paths:
            raw=target.read_bytes();u._atomic(target,b'changed',mode=0o640)
            with self.assertRaises(u.UpdateError):u.stage_clone(self.base,self.data,self.config,second,files,self.status,service_stopped=True,expected_maintenance_sha256=u.sha(self.hold))
            u._atomic(target,raw,mode=0o640)
        self.assertFalse(any(p.name.startswith('.backend-stage-') for p in (self.base/'releases').iterdir()))

    def test_generated_preflight_checks_identity_with_explicit_update_receipt(self):
        first,parent,args,output,second,files=self.generation_two()
        try:(self.base/'current').symlink_to(parent,target_is_directory=True)
        except OSError:self.skipTest('Directory symlink permission unavailable')
        with self.assertRaises(u.UpdateError):u.preflight(self.base,expected_parent=first['release'],expected_index=args['index_sha256'])
        result=u.preflight(self.base,expected_parent=first['release'],expected_index=args['index_sha256'],config=self.config,receipt=second)
        self.assertEqual(result['parentRelease'],first['release']);self.assertEqual(result['filesChanged'],0)

    def test_third_generation_can_inherit_unchanged_frontend_override_with_proof(self):
        first,parent,args,output,second,files=self.generation_two()
        child=u.stage_clone(self.base,self.data,self.config,second,files,self.status,service_stopped=True,expected_maintenance_sha256=u.sha(self.hold))
        comp=self.base/'releases'/child['release']/'.backend-update.json'
        (self.source/'helper/grand_arena.py').write_bytes(b'VERSION=3\n')
        third=u.build(self.source,self.root/'third-package',expected_helper_sha256=u.helper_source(self.source)[2],parent=child['release'],index_sha256=args['index_sha256'],baseline_receipt=output/'receipt.json',baseline_receipt_sha256=u.file_sha(output/'receipt.json'),parent_composition=comp,parent_composition_sha256=u.file_sha(comp),frontend_override=args['frontend_override'],frontend_override_sha256=args['frontend_override_sha256'])
        self.assertEqual(third['delta']['changed'],['helper/grand_arena.py'])
        u.validate_generated_parent(comp.parent,self.config,third)

    def test_second_generation_atomic_switch_and_rollback_on_linux(self):
        if os.name=='nt':self.skipTest('Run generated-parent atomic switch/rollback on Linux before cutover')
        first,parent,args,output,second,files=self.generation_two()
        (self.base/'current').symlink_to(parent,target_is_directory=True)
        before=u._tree(parent);private=u._tree(self.data);config=u._tree(self.config)
        child=u.stage_clone(self.base,self.data,self.config,second,files,self.status,service_stopped=True,expected_maintenance_sha256=u.sha(self.hold))
        u.activate(self.base,self.data,self.config,child,self.status,service_stopped=True)
        self.assertEqual((self.base/'current').resolve().name,child['release'])
        u.rollback(self.base,self.data,self.config,child,service_stopped=True)
        self.assertEqual((self.base/'current').resolve(),parent)
        self.assertEqual(u._tree(parent),before);self.assertEqual(u._tree(self.data),private);self.assertEqual(u._tree(self.config),config)


if __name__=='__main__':unittest.main()

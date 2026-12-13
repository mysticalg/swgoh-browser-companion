"""Synthetic immutable archive fixtures; no real bundles, network or accounts."""
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import private_frontend_transport as transport
from private_frontend_transport import TransportError,Limits


def sha(raw):return hashlib.sha256(raw).hexdigest()
def hashes(files):return {name:sha(raw) for name,raw in files.items()}


def item(name,raw=b'x',*,kind=tarfile.REGTYPE,link='',mode=0o644,pax=None):
    value=tarfile.TarInfo(name);value.size=len(raw) if kind==tarfile.REGTYPE else 0
    value.type=kind;value.linkname=link;value.mode=mode;value.mtime=123456
    value.pax_headers=pax or {}
    return value,raw if kind==tarfile.REGTYPE else None


def archive(path,files=(),extras=()):
    with tarfile.open(path,'w:gz',format=tarfile.PAX_FORMAT) as output:
        for name,raw in dict(files).items():
            value,data=item(name,raw);output.addfile(value,io.BytesIO(data))
        for value,raw in extras:output.addfile(value,io.BytesIO(raw) if raw is not None else None)
    return sha(path.read_bytes())


class FrontendTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.workspace=self.root/'workspace';self.workspace.mkdir()
        self.parent_files={
            'app/helper/server.py':b'print("fixture")\n',
            'app/assets/roster/catalogue.json':b'{"units":[]}',
            'app/dist/index.html':b'<script src="assets/old.js"></script>',
            'app/dist/assets/old.js':b'old content-addressed bundle',
            'app/dist/assets/native-room.glb':hashlib.shake_256(b'synthetic-native-asset').digest(32768),
            'app/dist/assets/native/.gitattributes':b'*.glb binary\n',
        }
        self.target_files={**self.parent_files,
            'app/dist/index.html':b'<script src="assets/new.js"></script>',
            'app/dist/assets/new.js':b'export const cacheHotfix=true;'}
        self.parent=self.root/'parent.tar.gz';self.target=self.root/'target.tar.gz'
        self.parent_sha=archive(self.parent,self.parent_files)
        self.target_sha=archive(self.target,self.target_files)
        self.delta=self.root/'delta.tar.gz';self.receipt=self.root/'receipt.json'
        self.output=self.workspace/'full.tar.gz'

    def build(self,**kwargs):
        return transport.build_delta(hashes(self.parent_files),self.parent_sha,self.target,self.target_sha,
            hashes(self.target_files),self.delta,self.receipt,**kwargs)

    def compose(self,result=None,**kwargs):
        result=result or self.build()
        return transport.compose(self.parent,self.delta,self.receipt,result['receiptSha256'],
                                 self.workspace,self.output,**kwargs)

    def tampered_delta(self,extras=(),files=None,*,suffix='bad'):
        result=self.build();receipt=json.loads(self.receipt.read_bytes())
        changed={n:self.target_files[n] for n in receipt['changedFiles']}
        path=self.root/(suffix+'.tar.gz');digest=archive(path,changed if files is None else files,extras)
        receipt['deltaArchiveSha256']=digest;raw=transport.canonical(receipt)
        receipt_path=self.root/(suffix+'.json');receipt_path.write_bytes(raw)
        return path,receipt_path,sha(raw)

    def test_roundtrip_final_bytes_complete_manifest_safe_modes_and_original_assets(self):
        built=self.build();sentinel=self.workspace/'keep.txt';sentinel.write_text('untouched')
        result=self.compose(built)
        self.assertEqual(result['bundleSha256'],sha(self.output.read_bytes()))
        self.assertEqual(result['targetTreeDigest'],transport.tree_digest(hashes(self.target_files)))
        self.assertEqual(result['fileCount'],len(self.target_files))
        self.assertNotEqual(result['bundleSha256'],self.target_sha)
        with tarfile.open(self.output,'r:gz') as full:
            members=full.getmembers()
            actual={m.name:full.extractfile(m).read() for m in members}
            self.assertTrue(all(m.isfile() and m.mode==0o644 and m.uid==m.gid==m.mtime==0 for m in members))
        self.assertEqual(actual,self.target_files)
        self.assertEqual(actual['app/dist/assets/native-room.glb'],self.parent_files['app/dist/assets/native-room.glb'])
        self.assertIn('app/dist/assets/old.js',actual)
        self.assertEqual(sentinel.read_text(),'untouched')
        tree=Path(result['workspaceTree']);self.assertEqual(tree.parent,self.workspace)
        self.assertTrue(tree.is_dir())

    def test_delta_is_changed_only_small_and_receipt_is_canonical_sidecar(self):
        result=self.build();receipt=json.loads(self.receipt.read_bytes())
        self.assertEqual(self.receipt.read_bytes(),transport.canonical(receipt))
        self.assertEqual(sha(self.receipt.read_bytes()),result['receiptSha256'])
        self.assertEqual(receipt['parentArchiveSha256'],self.parent_sha)
        self.assertEqual(receipt['targetArchiveSha256'],self.target_sha)
        self.assertEqual(receipt['deltaArchiveSha256'],sha(self.delta.read_bytes()))
        self.assertEqual(receipt['targetFiles'],hashes(self.target_files))
        with tarfile.open(self.delta) as delta:
            names=[m.name for m in delta.getmembers()]
        self.assertCountEqual(names,['app/dist/index.html','app/dist/assets/new.js'])
        self.assertNotIn('receipt.json',names)
        self.assertEqual((result['changedFileCount'],result['addedFileCount']),(2,1))
        self.assertLess(result['deltaBytes'],self.parent.stat().st_size//10)

    def test_backend_change_addition_and_any_parent_deletion_are_refused(self):
        for change in ('backend','new-backend','delete-old-asset','delete-helper'):
            with self.subTest(change=change):
                files=dict(self.target_files)
                if change=='backend':files['app/helper/server.py']=b'changed'
                elif change=='new-backend':files['app/helper/new.py']=b'added'
                elif change=='delete-old-asset':del files['app/dist/assets/old.js']
                else:del files['app/helper/server.py']
                with self.assertRaises(TransportError):
                    transport.build_delta(hashes(self.parent_files),self.parent_sha,self.target,self.target_sha,
                        hashes(files),self.delta,self.receipt)
        self.assertFalse(self.delta.exists());self.assertFalse(self.receipt.exists())

    def test_bad_parent_delta_or_receipt_digest_is_rejected_before_tree_creation(self):
        result=self.build();original_parent=self.parent.read_bytes();original_delta=self.delta.read_bytes()
        self.parent.write_bytes(original_parent+b'bad')
        with self.assertRaises(TransportError):self.compose(result)
        self.parent.write_bytes(original_parent)
        self.delta.write_bytes(original_delta+b'bad')
        with self.assertRaises(TransportError):self.compose(result)
        self.delta.write_bytes(original_delta)
        with self.assertRaises(TransportError):
            transport.compose(self.parent,self.delta,self.receipt,'0'*64,self.workspace,self.output)
        self.assertEqual(list(self.workspace.iterdir()),[])

    def test_bad_target_archive_digest_or_file_bytes_never_publishes_outputs(self):
        with self.assertRaises(TransportError):
            transport.build_delta(hashes(self.parent_files),self.parent_sha,self.target,'0'*64,
                                  hashes(self.target_files),self.delta,self.receipt)
        self.assertFalse(self.delta.exists())
        corrupt=dict(self.target_files);corrupt['app/dist/assets/new.js']=b'wrong file bytes'
        corrupt_sha=archive(self.target,corrupt)
        with self.assertRaises(TransportError):
            transport.build_delta(hashes(self.parent_files),self.parent_sha,self.target,corrupt_sha,
                                  hashes(self.target_files),self.delta,self.receipt)
        self.assertFalse(self.delta.exists());self.assertFalse(self.receipt.exists())

    def test_target_archive_missing_or_extra_regular_file_is_refused(self):
        for missing in (False,True):
            files=dict(self.target_files)
            if missing:del files['app/dist/assets/new.js']
            else:files['app/dist/assets/extra.js']=b'extra'
            digest=archive(self.target,files)
            with self.assertRaises(TransportError):
                transport.build_delta(hashes(self.parent_files),self.parent_sha,self.target,digest,
                                      hashes(self.target_files),self.delta,self.receipt)

    def test_duplicate_target_archive_entries_are_refused(self):
        digest=archive(self.target,self.target_files,[item('app/dist/index.html',self.target_files['app/dist/index.html'])])
        with self.assertRaises(TransportError):
            transport.build_delta(hashes(self.parent_files),self.parent_sha,self.target,digest,
                                  hashes(self.target_files),self.delta,self.receipt)

    def test_unsafe_noncanonical_private_and_portable_collision_manifest_paths(self):
        for path in ('/app/dist/x','app/dist/../helper/server.py','app//dist/x','app/dist/./x',
                     'app\\dist\\x','app/dist/a:stream','app/dist/x/','app/dist/.env',
                     'app/dist/sessions.json','app/dist/tokens.json.gz','app/dist/foo.log.gz',
                     'app/dist/key.pem','app/dist/telemetry.sqlite3','app/dist/CON.txt','app/dist/a.',
                     'app/dist/secrets/a.js','app/dist/x\x00.js'):
            with self.subTest(path=path),self.assertRaises(TransportError):
                transport.validate_manifest({**hashes(self.target_files),path:sha(b'x')})
        with self.assertRaises(TransportError):
            transport.validate_manifest({**hashes(self.target_files),'app/dist/INDEX.HTML':sha(b'x')})
        with self.assertRaises(TransportError):
            transport.validate_manifest({**hashes(self.target_files),'app/dist/assets/old.js/child':sha(b'x')})

    def test_delta_missing_extra_backend_directory_duplicate_or_bad_file_is_rejected(self):
        cases=['missing','extra','backend','directory','duplicate','bytes']
        for case in cases:
            with self.subTest(case=case):
                # A separate synthetic package per case avoids overwriting any
                # previously published immutable output from another attempt.
                with tempfile.TemporaryDirectory() as temp:
                    delta=self.root/'case.tar.gz';receipt=self.root/'case.json'
                    if self.delta.exists():self.delta.unlink()
                    if self.receipt.exists():self.receipt.unlink()
                    built=self.build();data=json.loads(self.receipt.read_bytes())
                    files={n:self.target_files[n] for n in data['changedFiles']};extras=[]
                    if case=='missing':files.pop(next(iter(files)))
                    elif case=='extra':files['app/dist/assets/extra.js']=b'extra'
                    elif case=='backend':files['app/helper/server.py']=b'changed'
                    elif case=='directory':extras=[item('app/dist/extra',kind=tarfile.DIRTYPE)]
                    elif case=='duplicate':extras=[item('app/dist/index.html',files['app/dist/index.html'])]
                    else:files['app/dist/index.html']=b'corrupt'
                    data['deltaArchiveSha256']=archive(delta,files,extras)
                    raw=transport.canonical(data);receipt.write_bytes(raw)
                    workspace=Path(temp)
                    with self.assertRaises(TransportError):
                        transport.compose(self.parent,delta,receipt,sha(raw),workspace,workspace/'out.tar.gz')

    def test_delta_links_special_mode_escape_sparse_and_pax_linkpath_are_rejected(self):
        for kind in (tarfile.SYMTYPE,tarfile.LNKTYPE,tarfile.FIFOTYPE,tarfile.GNUTYPE_SPARSE):
            with self.subTest(kind=kind):
                raw=io.BytesIO()
                with gzip.GzipFile(fileobj=raw,mode='wb') as zipped:
                    with tarfile.open(fileobj=zipped,mode='w|') as tar:
                        info,data=item('app/dist/a',kind=kind,link='../../bad' if kind in (tarfile.SYMTYPE,tarfile.LNKTYPE) else '')
                        tar.addfile(info)
                with self.assertRaises(TransportError):
                    list(transport.scan_tar(io.BytesIO(raw.getvalue())))
        for extra in (item('../escape'),item('app/dist/a',mode=0o4755),
                      item('app/dist/a',pax={'linkpath':'/unsafe'})):
            path=self.root/'unsafe.tar.gz';archive(path,{},[extra])
            with path.open('rb') as source,self.assertRaises(TransportError):list(transport.scan_tar(source))

    def test_resource_limits_use_small_declared_and_real_fixtures(self):
        info=tarfile.TarInfo('app/dist/huge.bin');info.size=100
        raw=gzip.compress(info.tobuf()+bytes(1024))
        with self.assertRaises(TransportError):
            list(transport.scan_tar(io.BytesIO(raw),Limits(file_bytes=10)))
        path=self.root/'limits.tar.gz';archive(path,{'app/dist/a':b'1234','app/dist/b':b'5678','app/dist/c':b'9012'})
        for limits in (Limits(expanded_bytes=10),Limits(files=2)):
            with path.open('rb') as source,self.assertRaises(TransportError):list(transport.scan_tar(source,limits))
        long='app/dist/'+('a'*110)+'.js';archive(path,{long:b'x'})
        with path.open('rb') as source,self.assertRaises(TransportError):
            list(transport.scan_tar(source,Limits(metadata_bytes=8)))

    def test_long_pax_paths_roundtrip_without_duplicate_or_metadata_payload(self):
        name='app/dist/assets/'+('a'*115)+'.js';self.target_files[name]=b'long path bytes'
        self.target_sha=archive(self.target,self.target_files)
        result=self.compose()
        with tarfile.open(self.output) as full:self.assertEqual(full.extractfile(name).read(),b'long path bytes')
        self.assertEqual(result['fileCount'],len(self.target_files))

    def test_existing_gitattributes_leaf_is_retained_but_other_hidden_paths_stay_refused(self):
        result=self.compose()
        with tarfile.open(self.output) as full:
            self.assertEqual(full.extractfile('app/dist/assets/native/.gitattributes').read(),b'*.glb binary\n')
        for path in ('app/dist/.git/config','app/dist/.npmrc','app/dist/.gitattributes/child.js'):
            with self.assertRaises(TransportError):transport._path(path)

    def test_unchanged_target_produces_valid_empty_delta_without_dropping_old_files(self):
        self.target_files=dict(self.parent_files);self.target_sha=archive(self.target,self.target_files)
        built=self.build();self.assertEqual(built['changedFileCount'],0)
        with tarfile.open(self.delta) as delta:self.assertEqual(delta.getmembers(),[])
        result=self.compose(built)
        self.assertEqual(result['fileCount'],len(self.parent_files))

    def test_truncated_tar_nonzero_tail_and_malformed_pax_fail_closed(self):
        for raw in (gzip.compress(bytes(512)),gzip.compress(bytes(1024)+b'nonzero hidden tail')):
            with self.assertRaises(TransportError):list(transport.scan_tar(io.BytesIO(raw)))
        info=tarfile.TarInfo('pax');info.type=tarfile.XHDTYPE;info.size=1
        malformed=gzip.compress(info.tobuf()+b'x'+bytes(511)+bytes(1024))
        with self.assertRaises(TransportError):list(transport.scan_tar(io.BytesIO(malformed)))

    def test_receipt_schema_noncanonical_encoding_duplicates_and_tree_mismatch_fail_closed(self):
        self.build();data=json.loads(self.receipt.read_bytes())
        variants=[]
        unknown=copy.deepcopy(data);unknown['extra']='not allowed';variants.append(transport.canonical(unknown))
        changed=copy.deepcopy(data);changed['targetTreeDigest']='0'*64;variants.append(transport.canonical(changed))
        changed=copy.deepcopy(data);changed['targetFileCount']+=1;variants.append(transport.canonical(changed))
        changed=copy.deepcopy(data);changed['changedFiles']['app/dist/index.html']['beforeSha256']='0'*64;variants.append(transport.canonical(changed))
        changed=copy.deepcopy(data);changed['schema']=True;variants.append(transport.canonical(changed))
        variants.append(json.dumps(data,indent=2).encode())
        variants.append(b'{"schema":1,"schema":1}')
        for raw in variants:
            with self.subTest(raw=raw[:50]),self.assertRaises(TransportError):
                transport.validate_receipt(raw,sha(raw))

    def test_parent_file_corruption_is_caught_even_when_archive_pin_is_reauthorized(self):
        result=self.build();changed=dict(self.parent_files);changed['app/helper/server.py']=b'wrong backend'
        digest=archive(self.parent,changed);data=json.loads(self.receipt.read_bytes())
        data['parentArchiveSha256']=digest;raw=transport.canonical(data);self.receipt.write_bytes(raw)
        with self.assertRaises(TransportError):
            transport.compose(self.parent,self.delta,self.receipt,sha(raw),self.workspace,self.output)
        self.assertFalse(self.output.exists())

    def test_existing_outputs_and_output_outside_workspace_are_not_overwritten(self):
        self.delta.write_bytes(b'keep')
        with self.assertRaises(TransportError):self.build()
        self.assertEqual(self.delta.read_bytes(),b'keep');self.delta.unlink()
        result=self.build();outside=self.root/'outside.tar.gz'
        with self.assertRaises(TransportError):
            transport.compose(self.parent,self.delta,self.receipt,result['receiptSha256'],self.workspace,outside)
        self.output.write_bytes(b'keep')
        with self.assertRaises(TransportError):self.compose(result)
        self.assertEqual(self.output.read_bytes(),b'keep')

    def test_cli_contract_build_and_compose_print_computed_digest_json(self):
        parent_manifest=self.root/'parent.json';target_manifest=self.root/'target.json'
        parent_manifest.write_bytes(transport.canonical(hashes(self.parent_files)))
        target_manifest.write_bytes(transport.canonical(hashes(self.target_files)))
        command=[sys.executable,str(ROOT/'tools/private_frontend_transport.py')]
        built=subprocess.run(command+['build','--parent-manifest',str(parent_manifest),
            '--parent-archive-sha256',self.parent_sha,'--target-archive',str(self.target),
            '--expected-target-archive-sha256',self.target_sha,'--target-manifest',str(target_manifest),
            '--delta',str(self.delta),'--receipt',str(self.receipt)],capture_output=True,timeout=15)
        self.assertEqual(built.returncode,0,built.stderr.decode());info=json.loads(built.stdout)
        full=subprocess.run(command+['compose','--parent-archive',str(self.parent),'--delta',str(self.delta),
            '--receipt',str(self.receipt),'--expected-receipt-sha256',info['receiptSha256'],
            '--workspace',str(self.workspace),'--output',str(self.output)],capture_output=True,timeout=15)
        self.assertEqual(full.returncode,0,full.stderr.decode());result=json.loads(full.stdout)
        self.assertEqual(result['bundleSha256'],sha(self.output.read_bytes()))
        self.assertEqual(result['fileCount'],len(self.target_files))


if __name__=='__main__':unittest.main()

"""Immutable frontend-only archive deltas; no network/deployment/account access.

receipt.json is a separate canonical sidecar, because it pins the delta tar's
SHA-256. A receipt embedded in that same tar could not pin its own archive hash.
"""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
import tempfile
import zlib

CHUNK = 1024 * 1024
MAX_JSON = 256 * CHUNK
REQUIRED = {'app/helper/server.py','app/dist/index.html','app/assets/roster/catalogue.json'}
PRIVATE_SUFFIXES = {'.pem','.key','.p12','.pfx','.db','.sqlite','.sqlite3','.jsonl','.log','.pyc','.pyo','.secret'}
PRIVATE_NAMES = {'credentials.json','sessions.json','session.json','auth.json','tokens.json',
                 'id_rsa','id_ed25519','.htpasswd','.netrc'}


class TransportError(ValueError):
    pass


@dataclass(frozen=True)
class Limits:
    expanded_bytes: int = 4 * 1024**3
    file_bytes: int = 512 * 1024**2
    files: int = 200000
    metadata_bytes: int = 65536

    def __post_init__(self):
        for name,ceiling in (('expanded_bytes',4*1024**3),('file_bytes',512*1024**2),
                             ('files',200000),('metadata_bytes',65536)):
            value=getattr(self,name)
            if type(value) is not int or not 1<=value<=ceiling:
                raise TransportError('Invalid archive resource limit')

    @property
    def stream_bytes(self):
        return self.expanded_bytes + self.files * 2048 + CHUNK


DEFAULT_LIMITS = Limits()


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode('utf8')


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def _sha(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-fA-F]{64}',value):
        raise TransportError('A complete SHA-256 digest is required')
    return value.lower()


def _pairs(values):
    result={}
    for key,value in values:
        if key in result:raise TransportError('Duplicate JSON identity')
        result[key]=value
    return result


def _json(raw):
    if len(raw)>MAX_JSON:raise TransportError('Manifest/receipt exceeds its size bound')
    try:
        return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=_pairs,
                          parse_constant=lambda _:(_ for _ in ()).throw(TransportError('Nonfinite JSON value')))
    except (UnicodeError,json.JSONDecodeError):
        raise TransportError('Invalid JSON document') from None


def _path(value, *, directory=False):
    if not isinstance(value,str):raise TransportError('Archive paths must be strings')
    if directory and value.endswith('/'):value=value[:-1]
    path=PurePosixPath(value)
    if (not value or len(value)>512 or path.is_absolute() or path.as_posix()!=value
            or '\\' in value or ':' in value or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in value)
            or any(p in ('.','..','') or p.endswith((' ','.')) or
                   p.startswith('.') and not (p=='.gitattributes' and i==len(path.parts)-1 and not directory)
                   for i,p in enumerate(path.parts))):
        raise TransportError('Noncanonical or escaping archive path')
    for part in path.parts:
        name=part.lower()
        if name in {'__pycache__','logs','sessions','secrets','credentials'}:
            raise TransportError('Private state directories are excluded')
        if re.fullmatch(r'(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?',name):
            raise TransportError('Nonportable archive path')
        while PurePosixPath(name).suffix in {'.gz','.br','.bz2','.xz','.zst','.zip'}:
            name=name.rsplit('.',1)[0]
        if name in PRIVATE_NAMES or PurePosixPath(name).suffix in PRIVATE_SUFFIXES:
            raise TransportError('Private state or key files are excluded')
    file_allowed=value=='app/assets/roster/catalogue.json' or value.startswith(('app/helper/','app/dist/'))
    dir_allowed=value in {'app','app/helper','app/dist','app/assets','app/assets/roster'} or value.startswith(('app/helper/','app/dist/'))
    if not (dir_allowed if directory else file_allowed):
        raise TransportError('Archive path is outside the application scope')
    return value


def validate_manifest(value,limits=DEFAULT_LIMITS):
    if not isinstance(value,dict) or not REQUIRED<=set(value) or len(value)>limits.files:
        raise TransportError('A complete bounded application file manifest is required')
    result={};folded=set();parents=set()
    for key,digest in value.items():
        name=_path(key)
        if name.casefold() in folded:raise TransportError('Duplicate portable file identity')
        folded.add(name.casefold());result[name]=_sha(digest)
        parents.update(p.as_posix() for p in PurePosixPath(name).parents)
    if set(result)&parents:raise TransportError('Manifest file/directory collision')
    return dict(sorted(result.items()))


def tree_digest(manifest):
    return sha_bytes(canonical(manifest))


def _absolute(path):
    path=Path(path).absolute()
    for node in (path,*path.parents):
        if node.is_symlink() or getattr(node,'is_junction',lambda:False)():
            raise TransportError('Filesystem links are excluded')
    return path.resolve()


@contextmanager
def _input(path,maximum):
    path=_absolute(path)
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as source:
        info=os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>maximum:
            raise TransportError('Input must be a bounded regular file')
        yield source
        after=os.fstat(source.fileno())
        if (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise TransportError('Input changed during verification')


def _hash_stream(source):
    source.seek(0);digest=hashlib.sha256()
    while True:
        chunk=source.read(CHUNK)
        if not chunk:break
        digest.update(chunk)
    source.seek(0);return digest.hexdigest()


@contextmanager
def verified_archive(path,expected,limits=DEFAULT_LIMITS):
    with _input(path,limits.stream_bytes) as source:
        if _hash_stream(source)!=_sha(expected):raise TransportError('Archive digest mismatch')
        yield source


def load_manifest(path,limits=DEFAULT_LIMITS):
    with _input(path,MAX_JSON) as source:return validate_manifest(_json(source.read(MAX_JSON+1)),limits)


class _Reader:
    def __init__(self,source,maximum):self.source=source;self.maximum=maximum;self.count=0
    def read(self,size):
        if size<0 or size>CHUNK:raise TransportError('Unbounded archive read refused')
        result=self.source.read(size);self.count+=len(result)
        if self.count>self.maximum:raise TransportError('Decompressed tar stream exceeds its bound')
        return result
    def exact(self,size):
        result=bytearray()
        while len(result)<size:
            part=self.read(min(CHUNK,size-len(result)))
            if not part:raise TransportError('Truncated tar member')
            result.extend(part)
        return bytes(result)


class _Body:
    def __init__(self,reader,size):self.reader=reader;self.remaining=size;self.digest=hashlib.sha256()
    def read(self,size=-1):
        size=min(self.remaining,CHUNK if size<0 else min(size,CHUNK))
        if not size:return b''
        result=self.reader.exact(size);self.remaining-=len(result);self.digest.update(result);return result
    def drain(self):
        while self.remaining:self.read(CHUNK)
        return self.digest.hexdigest()


def _pax(raw):
    result={};pos=0
    while pos<len(raw):
        space=raw.find(b' ',pos)
        if space<0 or space-pos>8 or not raw[pos:space].isdigit():raise TransportError('Invalid PAX length')
        length=int(raw[pos:space]);end=pos+length
        if end>len(raw) or end<=space+2 or raw[end-1:end]!=b'\n':raise TransportError('Invalid PAX record')
        try:key,value=raw[space+1:end-1].decode('utf8').split('=',1)
        except (UnicodeError,ValueError):raise TransportError('Invalid PAX text') from None
        if key in result or key not in {'path','mtime','atime','ctime','uid','gid','uname','gname'}:
            raise TransportError('Unsupported or duplicate PAX metadata')
        result[key]=value;pos=end
    return result


def scan_tar(source,limits=DEFAULT_LIMITS):
    """Bounded streaming tar reader, including bounded per-file PAX metadata.

    No extractall/getmembers and no unbounded PAX allocation. Consumers must
    finish each body before advancing; the reader drains and hashes it too.
    """
    source.seek(0);names=set();folded=set();files=set();parents=set();total=0;count=0;pending=None
    try:
        with gzip.GzipFile(fileobj=source,mode='rb') as zipped:
            reader=_Reader(zipped,limits.stream_bytes)
            while True:
                header=reader.exact(512)
                if header==bytes(512):
                    if pending is not None or reader.exact(512)!=bytes(512):raise TransportError('Invalid tar end marker')
                    tail=0
                    while True:
                        chunk=reader.read(CHUNK)
                        if not chunk:break
                        tail+=len(chunk)
                        if tail>CHUNK or any(chunk):raise TransportError('Unexpected trailing tar content')
                    break
                count+=1
                if count>limits.files*3+1024:raise TransportError('Tar header count exceeds its bound')
                info=tarfile.TarInfo.frombuf(header,'utf8','strict')
                if info.type in (tarfile.XHDTYPE,tarfile.GNUTYPE_LONGNAME):
                    if pending is not None or not 0<info.size<=limits.metadata_bytes:
                        raise TransportError('Unsupported or oversized tar metadata')
                    raw=reader.exact(info.size)
                    if info.type==tarfile.XHDTYPE:pending=_pax(raw)
                    else:
                        if not raw.endswith(b'\0') or b'\0' in raw[:-1]:raise TransportError('Invalid GNU long name')
                        pending={'path':raw[:-1].decode('utf8')}
                    padding=reader.exact((-info.size)%512)
                    if any(padding):raise TransportError('Nonzero metadata padding')
                    continue
                if pending is not None:
                    info.name=pending.get('path',info.name);pending=None
                if info.type not in (tarfile.REGTYPE,tarfile.AREGTYPE,tarfile.DIRTYPE) or info.linkname or info.mode&0o7000 or info.sparse:
                    raise TransportError('Links, special files/modes and sparse files are excluded')
                directory=info.type==tarfile.DIRTYPE;name=_path(info.name,directory=directory)
                if name in names or name.casefold() in folded:raise TransportError('Duplicate tar identity')
                names.add(name);folded.add(name.casefold())
                if any(p.as_posix() in files for p in PurePosixPath(name).parents) or not directory and name in parents:
                    raise TransportError('Tar file/directory collision')
                if directory and info.size or not 0<=info.size<=limits.file_bytes:
                    raise TransportError('Tar member size exceeds its bound')
                if not directory:
                    files.add(name);parents.update(p.as_posix() for p in PurePosixPath(name).parents)
                    total+=info.size
                    if len(files)>limits.files or total>limits.expanded_bytes:raise TransportError('Expanded archive exceeds its bound')
                body=_Body(reader,info.size);info.name=name
                yield info,body
                body.drain()
                if any(reader.exact((-info.size)%512)):raise TransportError('Nonzero member padding')
    except TransportError:raise
    except (tarfile.TarError,UnicodeError,EOFError,OSError,ValueError,zlib.error):
        raise TransportError('Invalid or incomplete gzip/tar stream') from None


def _outputs(*paths):
    values=[_absolute(p) for p in paths]
    if len(set(values))!=len(values) or any(p.exists() or not p.parent.is_dir() for p in values):
        raise TransportError('Outputs must be distinct new files in existing directories')
    return values


@contextmanager
def _tar_writer(destination):
    with gzip.GzipFile(filename='',fileobj=destination,mode='wb',mtime=0) as zipped:
        with tarfile.open(fileobj=zipped,mode='w|',format=tarfile.PAX_FORMAT) as archive:yield archive


def _regular(name,size):
    info=tarfile.TarInfo(name);info.size=size;info.mode=0o644;info.mtime=0
    info.uid=info.gid=0;info.uname=info.gname='';return info


def _publish(stage,path):
    stage.seek(0)
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as target:
        while True:
            chunk=stage.read(CHUNK)
            if not chunk:break
            target.write(chunk)
        target.flush();os.fsync(target.fileno())


def _diff(parent,target):
    if not set(parent)<=set(target):raise TransportError('Frontend deltas cannot delete parent files')
    changed={path for path,digest in target.items() if parent.get(path)!=digest}
    if any(not p.startswith('app/dist/') for p in changed):raise TransportError('Frontend deltas cannot change/add backend or other files')
    return changed


def build_delta(parent_manifest,parent_archive_sha256,target_archive,expected_target_archive_sha256,
                target_manifest,delta_output,receipt_output,*,limits=DEFAULT_LIMITS):
    parent=validate_manifest(parent_manifest,limits);target=validate_manifest(target_manifest,limits)
    changed=_diff(parent,target);delta_output,receipt_output=_outputs(delta_output,receipt_output)
    changes={};seen={}
    with verified_archive(target_archive,expected_target_archive_sha256,limits) as source, tempfile.TemporaryFile(dir=delta_output.parent) as stage:
        with _tar_writer(stage) as archive:
            for info,body in scan_tar(source,limits):
                if info.isdir():continue
                if info.name not in target:raise TransportError('Target archive has an extra file')
                if info.name in changed:
                    archive.addfile(_regular(info.name,info.size),body)
                    changes[info.name]=dict(beforeSha256=parent.get(info.name),sha256=target[info.name],size=info.size)
                digest=body.drain();seen[info.name]=digest
                if digest!=target[info.name]:raise TransportError('Target file digest mismatch')
        if seen!=target:raise TransportError('Target archive does not exactly match its full manifest')
        delta_sha=_hash_stream(stage)
        receipt=dict(schema=1,kind='private-frontend-delta',parentArchiveSha256=_sha(parent_archive_sha256),
                     targetArchiveSha256=_sha(expected_target_archive_sha256),deltaArchiveSha256=delta_sha,
                     parentTreeDigest=tree_digest(parent),targetTreeDigest=tree_digest(target),
                     targetFileCount=len(target),targetFiles=target,changedFiles=changes)
        raw=canonical(receipt)
        if len(raw)>MAX_JSON:raise TransportError('Receipt exceeds its size bound')
        _publish(stage,delta_output)
        with receipt_output.open('xb') as destination:
            destination.write(raw);destination.flush();os.fsync(destination.fileno())
    return dict(deltaSha256=delta_sha,receiptSha256=sha_bytes(raw),targetTreeDigest=receipt['targetTreeDigest'],
                fileCount=len(target),changedFileCount=len(changes),
                addedFileCount=sum(v['beforeSha256'] is None for v in changes.values()),deltaBytes=delta_output.stat().st_size)


def validate_receipt(raw,expected_sha256,limits=DEFAULT_LIMITS):
    if sha_bytes(raw)!=_sha(expected_sha256):raise TransportError('Receipt digest mismatch')
    receipt=_json(raw)
    fields={'schema','kind','parentArchiveSha256','targetArchiveSha256','deltaArchiveSha256',
            'parentTreeDigest','targetTreeDigest','targetFileCount','targetFiles','changedFiles'}
    if (not isinstance(receipt,dict) or set(receipt)!=fields or type(receipt['schema']) is not int
            or receipt['schema']!=1 or receipt['kind']!='private-frontend-delta' or canonical(receipt)!=raw):
        raise TransportError('Receipt schema/canonical encoding mismatch')
    for key in ('parentArchiveSha256','targetArchiveSha256','deltaArchiveSha256','parentTreeDigest','targetTreeDigest'):
        if _sha(receipt[key])!=receipt[key]:raise TransportError('Noncanonical receipt digest')
    target=validate_manifest(receipt['targetFiles'],limits)
    if type(receipt['targetFileCount']) is not int or receipt['targetFileCount']!=len(target) or tree_digest(target)!=receipt['targetTreeDigest']:
        raise TransportError('Target tree/count mismatch')
    changes=receipt['changedFiles']
    if not isinstance(changes,dict) or len(changes)>limits.files:raise TransportError('Invalid changed-file map')
    parent=dict(target);total=0
    for name,row in changes.items():
        _path(name)
        if (not name.startswith('app/dist/') or name not in target or not isinstance(row,dict)
                or set(row)!={'beforeSha256','sha256','size'} or row['sha256']!=target[name]
                or type(row['size']) is not int or not 0<=row['size']<=limits.file_bytes):
            raise TransportError('Invalid or non-frontend delta identity')
        total+=row['size']
        if total>limits.expanded_bytes:raise TransportError('Delta expanded bytes exceed bound')
        if row['beforeSha256'] is None:del parent[name]
        else:
            old=_sha(row['beforeSha256'])
            if old!=row['beforeSha256'] or old==row['sha256']:raise TransportError('Invalid previous file identity')
            parent[name]=old
    parent=validate_manifest(parent,limits)
    if tree_digest(parent)!=receipt['parentTreeDigest'] or _diff(parent,target)!=set(changes):
        raise TransportError('Parent tree/delta preservation mismatch')
    return receipt,parent,target


def _tree_file(root,name,body):
    target=root.joinpath(*PurePosixPath(name).parts)
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if not target.resolve().is_relative_to(root):raise TransportError('Extraction escaped the fresh workspace tree')
    with target.open('xb') as destination:
        while body.remaining:destination.write(body.read(CHUNK))
    target.chmod(0o644)


def _verify_tree(root,expected,limits):
    observed={};total=0
    for directory,dirs,files in os.walk(root,followlinks=False):
        for name in dirs:
            node=Path(directory)/name
            if node.is_symlink() or not stat.S_ISDIR(node.lstat().st_mode):raise TransportError('Unexpected staging directory type')
        for name in files:
            path=Path(directory)/name;key=path.relative_to(root).as_posix();_path(key)
            with _input(path,limits.file_bytes) as source:
                total+=os.fstat(source.fileno()).st_size
                if total>limits.expanded_bytes or len(observed)>=limits.files:raise TransportError('Final tree exceeds bound')
                observed[key]=_hash_stream(source)
    if observed!=expected:raise TransportError('Final complete file map mismatch')


def compose(parent_archive,delta_archive,receipt_path,expected_receipt_sha256,workspace,output,*,limits=DEFAULT_LIMITS):
    with _input(receipt_path,MAX_JSON) as source:raw=source.read(MAX_JSON+1)
    receipt,parent,target=validate_receipt(raw,expected_receipt_sha256,limits)
    workspace=_absolute(workspace)
    if not workspace.is_dir():raise TransportError('An explicit existing workspace is required')
    output,=_outputs(output)
    if not output.is_relative_to(workspace):raise TransportError('Output must stay inside the explicit workspace')
    changed=receipt['changedFiles'];written=0
    with verified_archive(parent_archive,receipt['parentArchiveSha256'],limits) as old, verified_archive(delta_archive,receipt['deltaArchiveSha256'],limits) as delta:
        # Only this newly allocated tree is written; it is intentionally retained
        # on success/failure. No arbitrary recursive cleanup API is provided.
        tree=Path(tempfile.mkdtemp(prefix='frontend-compose-',dir=workspace)).resolve()
        if tree.parent!=workspace:raise TransportError('Unexpected fresh workspace path')
        observed={}
        for info,body in scan_tar(old,limits):
            if info.isdir():continue
            if info.name not in parent:raise TransportError('Parent has an extra file')
            if info.name not in changed:
                written+=info.size
                if written>limits.expanded_bytes:raise TransportError('Final expanded bytes exceed bound')
                _tree_file(tree,info.name,body)
            observed[info.name]=body.drain()
            if observed[info.name]!=parent[info.name]:raise TransportError('Parent file digest mismatch')
        if observed!=parent:raise TransportError('Parent does not exactly match its pinned tree')
        seen=set()
        for info,body in scan_tar(delta,limits):
            row=changed.get(info.name)
            if not info.isfile() or row is None or info.name in seen or info.size!=row['size']:
                raise TransportError('Delta members must exactly match changedFiles')
            seen.add(info.name);written+=info.size
            if written>limits.expanded_bytes:raise TransportError('Final expanded bytes exceed bound')
            _tree_file(tree,info.name,body)
            if body.drain()!=row['sha256']:raise TransportError('Delta file digest mismatch')
        if seen!=set(changed):raise TransportError('Delta is missing a changed file')
        _verify_tree(tree,target,limits)
        with tempfile.TemporaryFile(dir=workspace) as stage:
            with _tar_writer(stage) as archive:
                for name,digest in sorted(target.items()):
                    path=tree.joinpath(*PurePosixPath(name).parts)
                    with _input(path,limits.file_bytes) as source:
                        if _hash_stream(source)!=digest:raise TransportError('Final file changed before composition')
                        archive.addfile(_regular(name,os.fstat(source.fileno()).st_size),source)
            final={}
            for info,body in scan_tar(stage,limits):
                if not info.isfile():raise TransportError('Composed archive contains a non-regular member')
                final[info.name]=body.drain()
            if final!=target:raise TransportError('Composed archive did not preserve final file bytes')
            bundle_sha=_hash_stream(stage);_publish(stage,output)
    return dict(bundleSha256=bundle_sha,fileCount=len(target),targetTreeDigest=receipt['targetTreeDigest'],
                receiptSha256=sha_bytes(raw),bundleBytes=output.stat().st_size,workspaceTree=str(tree))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    build=sub.add_parser('build')
    for key in ('parent-manifest','parent-archive-sha256','target-archive','expected-target-archive-sha256','target-manifest','delta','receipt'):
        build.add_argument('--'+key,required=True)
    full=sub.add_parser('compose')
    for key in ('parent-archive','delta','receipt','expected-receipt-sha256','workspace','output'):
        full.add_argument('--'+key,required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='build':
            result=build_delta(load_manifest(args.parent_manifest),args.parent_archive_sha256,args.target_archive,
                args.expected_target_archive_sha256,load_manifest(args.target_manifest),args.delta,args.receipt)
        else:
            result=compose(args.parent_archive,args.delta,args.receipt,args.expected_receipt_sha256,args.workspace,args.output)
        print(json.dumps(result,sort_keys=True));return 0
    except (TransportError,OSError) as error:
        print('Frontend transport refused: '+(str(error) if isinstance(error,TransportError) else type(error).__name__),file=sys.stderr)
        return 2


if __name__=='__main__':raise SystemExit(main())

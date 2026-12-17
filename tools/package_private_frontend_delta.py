"""Create a private additive frontend delta against the currently served release."""
import argparse, gzip, hashlib, json, tarfile, tempfile
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files_under(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', type=Path, required=True)
    ap.add_argument('--parent-archive', type=Path, required=True)
    ap.add_argument('--parent-release', required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        parent_root = Path(temp) / 'parent'; parent_root.mkdir()
        with gzip.open(args.parent_archive, 'rb') as stream, tarfile.open(fileobj=stream, mode='r:') as archive:
            archive.extractall(parent_root)
        parent = files_under(parent_root)
    build = files_under(args.build)
    assert 'index.html' in parent and 'index.html' in build
    before = sha(parent['index.html'])
    changed = {}
    for name, body in build.items():
        if name not in ('index.html',) and not name.startswith('assets/'):
            continue
        if name not in parent:
            changed[name] = body
        elif name != 'index.html' and parent[name] != body:
            raise SystemExit(f'refusing to overwrite immutable parent asset: {name}')
    changed['index.html'] = build['index.html']
    digest = sha(''.join(f'{n}:{sha(build[n])}\n' for n in sorted(changed)).encode())
    receipt = {
        'schema': 1,
        'kind': 'additive-private-frontend',
        'sourceCommit': digest[:40],
        'parentRelease': args.parent_release,
        'indexBeforeSha256': before,
        'indexAfterSha256': sha(build['index.html']),
        'sourceBuildIndexSha256': sha(build['index.html']),
        'files': {n: {'size': len(b), 'sha256': sha(b)} for n, b in sorted(changed.items())},
        'archiveSha256': None,
    }
    archive_path = args.output / 'frontend.tar.gz'
    with tarfile.open(archive_path, 'w:gz') as archive:
        for name, body in sorted(changed.items()):
            info = tarfile.TarInfo(name); info.size = len(body); info.mode = 0o644; info.mtime = 0
            import io
            archive.addfile(info, io.BytesIO(body))
    receipt['archiveSha256'] = sha(archive_path.read_bytes())
    (args.output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'files': len(changed), 'before': before, 'after': receipt['indexAfterSha256'], 'archiveSha256': receipt['archiveSha256']}))


if __name__ == '__main__':
    main()

"""Offline, fail-closed SWGoH nginx header transform. Never touches live config."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat

NO_STORE='private, no-store'
IMMUTABLE='private, max-age=31536000, immutable'
VARIABLE='$swgoh_published_assets_cache_control_v1'
MAP_FILENAME='swgoh-published-assets-cache-v1.conf'
COMMON='''    auth_basic off;
    access_log off;
    error_log /dev/null crit;
    add_header Cache-Control "private, no-store" always;
    add_header X-Robots-Tag "noindex, nofollow, noarchive" always;
    proxy_hide_header Cache-Control;
    proxy_hide_header X-Robots-Tag;
    proxy_no_cache 1;
    proxy_cache_bypass 1;
    proxy_buffering off;
    proxy_request_buffering off;
    proxy_set_header Host 127.0.0.1:18865;
    proxy_set_header Authorization "";
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For "";
    proxy_set_header X-Real-IP "";
    proxy_redirect off;
    client_max_body_size 128m;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    proxy_pass http://127.0.0.1:18865/;
'''
EXPECTED=('# Managed by swgoh-private-service installer v1\nlocation = /starwars {\n'+COMMON.replace('proxy_pass http://127.0.0.1:18865/;','proxy_pass http://127.0.0.1:18865/__companion_entry;')+'}\n\nlocation ^~ /starwars/ {\n'+COMMON+'}\n').encode()
MAP=('''# SWGoH published byte-immutable assets ONLY; no shared/proxy response cache.
# Install once in an ORIGINAL nginx http-context include, never server context.
# $uri is normalized; $is_args excludes every query, including version aliases.
map "$request_method:$status:$is_args:$uri" '''+VARIABLE+''' {
    default "private, no-store";
    "~^(?:GET|HEAD):(?:200|206|304)::/starwars/assets/[A-Za-z0-9_/-][A-Za-z0-9_./-]*$" "private, max-age=31536000, immutable";
}
''').encode()

class PatchError(ValueError):pass
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()

def transform(raw,expected_sha256):
    if not re.fullmatch('[a-f0-9]{64}',expected_sha256) or sha(raw)!=expected_sha256:
        raise PatchError('Original snippet SHA mismatch')
    if raw!=EXPECTED:
        raise PatchError('Unrecognized/absent/duplicate/ambiguous SWGoH open-access snippet; no patch')
    old=b'    add_header Cache-Control "private, no-store" always;'
    prefix,body=raw.split(b'location ^~ /starwars/ {\n')
    if body.count(old)!=1:raise PatchError('Expected exactly one scoped Cache-Control header')
    updated=prefix+b'location ^~ /starwars/ {\n'+body.replace(old,('    add_header Cache-Control '+VARIABLE+' always;').encode(),1)
    return updated,MAP

def rollback(current,original,expected_after_sha256,expected_before_sha256):
    if sha(current)!=expected_after_sha256 or sha(original)!=expected_before_sha256:
        raise PatchError('Rollback bytes drifted; no overwrite')
    new,_=transform(original,expected_before_sha256)
    if current!=new:raise PatchError('Rollback does not match this transform')
    return original

def policy_probe(method,status,uri,has_query=False):
    """Test oracle for the exact nginx map. uri MUST be nginx-normalized $uri."""
    key=f'{method}:{status}:{"?" if has_query else ""}:{uri}'
    return IMMUTABLE if re.fullmatch(r'(?:GET|HEAD):(?:200|206|304)::/starwars/assets/[A-Za-z0-9_/-][A-Za-z0-9_./-]*',key) else NO_STORE

def prepare(snippet,output,expected_sha256):
    snippet=Path(snippet);info=snippet.lstat()
    if not stat.S_ISREG(info.st_mode) or snippet.is_symlink() or info.st_size>64*1024:
        raise PatchError('Expected a bounded copied regular snippet, not live config/symlink')
    output=Path(output).resolve()
    # This command deliberately cannot install nginx configuration.
    if any(output==Path(p) or Path(p) in output.parents for p in ('/etc','/opt','/var/lib','/run')):
        raise PatchError('Preparation output must stay outside live configuration/data/service paths')
    old=snippet.read_bytes();new,extra=transform(old,expected_sha256)
    receipt={'schema':1,'kind':'swgoh-static-cache-header-only-preparation','beforeSha256':sha(old),'afterSha256':sha(new),'mapSha256':sha(extra),'mapFilename':MAP_FILENAME,'httpContextRequired':True,'unrecognizedConfigRejected':True,'apiAndMutableNoStore':True,'sharedProxyCacheEnabled':False,'queryCachingEnabled':False,'routingOrAuthenticationChanged':False,'sourceAttestation':'Owner guarantees published assets paths never change bytes; mutable aliases excluded','applied':False,'reloaded':False}
    files={'snippet-before.conf':old,'snippet-after.conf':new,MAP_FILENAME:extra,'receipt.json':canonical(receipt)}
    output.mkdir(parents=True,exist_ok=True)
    for name,body in files.items():
        path=output/name
        if path.is_symlink() or path.exists() and path.read_bytes()!=body:raise PatchError('Preparation output collision')
    for name,body in files.items():(output/name).write_bytes(body)
    return receipt

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--snippet',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--expected-snippet-sha256',required=True)
    args=parser.parse_args();print(json.dumps(prepare(args.snippet,args.output,args.expected_snippet_sha256),sort_keys=True))
if __name__=='__main__':main()

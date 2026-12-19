"""Map original named native stat queries to protocol stat IDs explicitly."""
import argparse,gzip,hashlib,json,re
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('native_enum',type=Path);p.add_argument('protocol_enum',type=Path);a=p.parse_args()
native_raw=a.native_enum.read_bytes();protocol_raw=a.protocol_enum.read_bytes()
def enum(raw):return {k:int(v) for k,v in re.findall(r'^\s*(\w+)\s*=\s*(\d+),',raw.decode('utf8'),re.M)}
native=enum(native_raw);protocol=enum(protocol_raw)
normalized={k.removeprefix('UNITSTAT'):v for k,v in protocol.items()}
rows={name:dict(native=value,protocol=normalized[name.replace('_','')]) for name,value in native.items() if name!='UNDEFINED' and name.replace('_','') in normalized}
if len(rows)!=62 or len({r['protocol'] for r in rows.values()})!=62:raise SystemExit('Native/protocol stat enums are incomplete or ambiguous')
out=Path(__file__).resolve().parents[1]/'helper/stat-query-catalogue.json.gz'
out.write_bytes(gzip.compress(json.dumps(dict(build='0.41.1',sources=dict(nativeEnumSha256=hashlib.sha256(native_raw).hexdigest(),protocolEnumSha256=hashlib.sha256(protocol_raw).hexdigest()),stats=rows),sort_keys=True,separators=(',',':')).encode(),mtime=0))
print(f'{len(rows)} named native-to-protocol stat mappings extracted')

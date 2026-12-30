"""Copy login-calendar definitions from the installed native GameData tables."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import sys

HELPER=Path(__file__).resolve().parents[1]/'helper'
sys.path.insert(0,str(HELPER))
from protocol import decode,text


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def build(paths,metadata_version):
 definitions=None;sources=[];segments=[]
 for path in paths:
  raw=path.read_bytes();table=decode(raw).get(4013,[])
  if not table:continue
  rows={}
  for entry in table:
   row=decode(entry);identity=text(row,1)
   if not identity or len(row.get(1,[]))!=1 or identity in rows:raise ValueError('Ambiguous native calendar identity')
   rows[identity]=base64.b64encode(entry).decode()
  if definitions is not None and definitions!=rows:raise ValueError('Native calendar segments disagree')
  definitions=rows;segments.append(path.name.split('_')[1])
  sources.append(dict(path=str(path.resolve()),sourceSha256=hashlib.sha256(raw).hexdigest(),tag=4013,
                      count=len(rows),definitionsSha256=hashlib.sha256(canonical(rows)).hexdigest()))
 if not definitions:raise ValueError('No native login calendar table was supplied')
 source=dict(schema=1,metadataVersion=metadata_version,segmentedContentVersions=sorted(set(segments)),definitions=definitions)
 payload=canonical(source)
 proof=dict(schema=1,metadataVersion=metadata_version,gameDataTag=4013,definitionCount=len(definitions),
            uncompressedCatalogueSha256=hashlib.sha256(payload).hexdigest(),
            parsedDefinitionsSha256=hashlib.sha256(canonical(definitions)).hexdigest(),sources=sources)
 return payload,proof


if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('sources',type=Path,nargs='+');parser.add_argument('--metadata-version',required=True)
 parser.add_argument('--out-dir',type=Path,default=HELPER)
 args=parser.parse_args();payload,proof=build(args.sources,args.metadata_version)
 (args.out_dir/'calendar-catalogue.json.gz').write_bytes(gzip.compress(payload,compresslevel=9,mtime=0))
 (args.out_dir/'calendar-catalogue-source.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(dict(count=proof['definitionCount'],sha256=proof['uncompressedCatalogueSha256'],metadataVersion=args.metadata_version)))

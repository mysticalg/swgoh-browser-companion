"""Copy public Era reward thresholds and Overcharge recommendations."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'helper'))
from protocol import decode,first,text


def build(path):
 raw=path.read_bytes();data=decode(raw);eras={}
 for value in data.get(4023,[]):
  row=decode(value);config=decode(first(row,26,b''));identity=text(row,1)
  if not identity or not config:continue
  recommendations={}
  for value in config.get(3,[]):
   entry=decode(value);base=text(entry,1);groups=[item.decode() for item in entry.get(2,[])]
   if not base or base in recommendations or len(set(groups))!=len(groups):raise ValueError('Ambiguous native recommendations')
   recommendations[base]=groups
  rewards=[dict(start=first(decode(value),1),end=first(decode(value),2)) for value in row.get(12,[])]
  eras[identity]=dict(start=first(row,9),end=first(row,10),overchargeId=text(config,1),maxPoints=first(config,2),recommendations=recommendations,rewards=rewards)
 if not eras:raise ValueError('No native Era automation definitions')
 return dict(schema=1,source=dict(path=str(path.resolve()),sha256=hashlib.sha256(raw).hexdigest(),tag=4023),eras=eras)


if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);args=parser.parse_args()
 result=build(args.source)
 payload=json.dumps(result,sort_keys=True,separators=(',',':')).encode()
 (ROOT/'helper/era-automation-catalogue.json.gz').write_bytes(gzip.compress(payload,mtime=0))
 print('Copied',len(result['eras']),'native Era reward/recommendation sets')

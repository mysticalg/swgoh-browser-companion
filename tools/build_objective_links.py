"""Restore native top-level quest action links omitted by the compact catalogue."""
import argparse,gzip,json
from pathlib import Path

def add_links(catalogue,source):
 native={row['id']:row for row in source['data']}
 result={}
 for id,meta in catalogue.items():
  row=native.get(id)
  if row is None or any(row.get(key)!=meta.get(key) for key in ('nameKey','descKey','type')):
   raise ValueError('Challenge source does not match compact catalogue: '+id)
  result[id]=dict(meta,actionLinkDef=row.get('actionLinkDef'))
 return result

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);parser.add_argument('catalogue',type=Path);args=parser.parse_args()
 source=json.loads(args.source.read_text(encoding='utf8'))
 with gzip.open(args.catalogue,'rt',encoding='utf8') as f:catalogue=json.load(f)
 result=add_links(catalogue,source)
 with args.catalogue.open('wb') as output,gzip.GzipFile(filename='',fileobj=output,mode='wb',mtime=0) as compressed:
  compressed.write(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode('utf8'))
 print(f"Restored {sum(bool(r['actionLinkDef']) for r in result.values())} native root links across {len(result)} challenges · {source['version']}")

if __name__=='__main__':main()

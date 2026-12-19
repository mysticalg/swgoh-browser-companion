"""Pin public datacron costs and Lightspeed-token upgrade definitions."""
import argparse,gzip,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('source',type=Path);a=p.parse_args();tables={};sources={}
for key,file in [('sets','datacronSet.json'),('templates','datacronTemplate.json'),('recipes','datacron-recipes-current.json'),('tokens','lightspeedToken.json')]:
 raw=(a.source/file).read_bytes();d=json.loads(raw);sources[key]=dict(version=d['version'],sha256=hashlib.sha256(raw).hexdigest());tables[key]={str(r['id']):r for r in d['data']}
if len({s['version'] for s in sources.values()})!=1:raise SystemExit('Consumable source versions disagree')
ids={t.get('upgradeCostRecipeId') for s in tables['sets'].values() for t in s.get('tier',[])+s.get('focusedTier',[])}|{t.get('overrideUpgradeCostRecipeId') for s in tables['templates'].values() for t in s.get('tier',[])}
tables['recipes']={id:r for id,r in tables['recipes'].items() if id in ids}
out=Path(__file__).resolve().parents[1]/'helper/consumable-upgrade-catalogue.json.gz';out.write_bytes(gzip.compress(json.dumps(dict(sources=sources,**tables),separators=(',',':')).encode(),mtime=0));print({k:len(v) for k,v in tables.items()})

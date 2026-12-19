"""Build from version-matched swgoh-utils/gamedata JSON downloads, never accounts."""
import argparse,gzip,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('game_data',type=Path);p.add_argument('progressions',type=Path);a=p.parse_args()
raw=a.game_data.read_bytes();progress_raw=a.progressions.read_bytes();game=json.loads(raw);progress=json.loads(progress_raw)
if game['version']!=progress['version']:raise SystemExit('Game data versions disagree')
data=dict(version=game['version'],**game['data'])
data['emptyAdditiveProgressions']=sorted(r['id'] for r in progress['data'] if r['operation']==1 and not r['stat']['stat'])
data['sources']=dict(repository='https://github.com/swgoh-utils/gamedata',gameDataSha256=hashlib.sha256(raw).hexdigest(),statProgressionSha256=hashlib.sha256(progress_raw).hexdigest(),calculator='https://github.com/swgoh-utils/swgoh-stat-calc',calculatorCommit='e42bf44898c92276143e766e7bb82be9790c4eec')
target=Path(__file__).resolve().parents[1]/'helper/stat-catalogue.json.gz'
target.write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
print(json.dumps(dict(version=data['version'],characters=sum(u['combatType']==1 for u in data['unitData'].values()),emptyAdditiveProgressions=len(data['emptyAdditiveProgressions']),sources=data['sources'])))

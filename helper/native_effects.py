"""Actual owned ability-tier descriptions for native gameplay planning, not counts."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text
from events import UNITS
with gzip.open(Path(__file__).with_name('native-effect-catalogue.json.gz'),'rt',encoding='utf-8') as f:DATA=json.load(f)
def effects(description):
 clean=re.sub(r'\[[^\]]*\]','',description)
 out=[]
 for label,tag in (('Target Lock','target_lock'),('Armor Shred','armorshred_effect')):
  if re.search(r'\binflict\w*\b.{0,100}\b'+label+r'\b',clean,re.I|re.S):out.append(tag)
 if re.search(r'\b(?:gain\w*|grant\w*)\b.{0,100}\bOffense Up\b',clean,re.I|re.S):out.append('offense_up')
 return out
def options(initial,profile):
 owned={u['definition']:u for u in profile.get('roster',[])};skills={}
 for raw in decode(first(initial,5,b'')).get(1,[]):
  u=decode(raw);base=text(u,2).split(':')[0]
  for r in u.get(16,[]):
   s=decode(r);skills[(base,text(s,1))]=first(s,2)
 rows=[]
 for a in DATA['abilities']:
  if a['unit'] not in owned or UNITS.get(a['unit'],{}).get('type')!=1:continue
  rank=skills.get((a['unit'],a['skill']))
  if rank is None or not 0<=rank<len(a['descriptions']):continue
  desc=a['descriptions'][rank];tags=effects(desc)
  if not tags:continue
  rows.append(dict(base=a['unit'],ability=a['ability'],skill=a['skill'],name=a['name'],skillTier=rank,displayRank=rank+1,description=desc,effects=tags,level=owned[a['unit']]['level'],note='Candidate from the owned ability tier. Verify its actual native UI availability and conditions; no effect count is assumed.'))
 return sorted(rows,key=lambda a:a['level'],reverse=True)

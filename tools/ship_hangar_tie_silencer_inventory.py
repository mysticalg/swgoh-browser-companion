"""Inventory exact staged package bytes; refuse changes outside the new namespace."""
import subprocess,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/ship-hangar-tie-silencer';SELF='work/ship-hangar-tie-silencer/inventory.json'
def allowed(p):
 return p.startswith(('assets/ship-hangar-tie-silencer/','work/ship-hangar-tie-silencer/','tools/ship_hangar_tie_silencer','tests/ship-hangar-tie-silencer','tests/test_ship_hangar_tie_silencer')) or p=='docs/ship-hangar-tie-silencer.md'
def main():
 rows=subprocess.check_output(['git','diff','--cached','--name-status'],cwd=ROOT,text=True).splitlines();files=[]
 for row in rows:
  status,p=row.split('\t');assert status=='A' and allowed(p),(status,p)
  if p==SELF:continue
  raw=subprocess.check_output(['git','show',':'+p],cwd=ROOT);disk=(ROOT/p).read_bytes();files.append(dict(path=p,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),workingSha256=hashlib.sha256(disk).hexdigest()))
 cap=json.loads((ROOT/'assets/ship-hangar-tie-silencer/capability.json').read_bytes());by={x['path']:x for x in files}
 for item in cap['ownedAssets']:assert by['assets/ship-hangar-tie-silencer/'+item['file']]['sha256']==item['sha256']
 for p in files:
  if p['path'].startswith(('assets/','work/')):assert p['sha256']==p['workingSha256'],p['path']
 result=dict(baseCommit=cap['baseCommit'],branch='codex/ship-hangar-tie-silencer',capabilitySha256=by['assets/ship-hangar-tie-silencer/capability.json']['sha256'],files=files,inventoryExcludesItself=True,scope='Exact added Git-index bytes; only new owned paths; dependency receipts embedded in capability/source. Final commit is reported after commit.')
 (WORK/'inventory.json').write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps(dict(files=len(files)+1,bytesExcludingInventory=sum(x['bytes'] for x in files),capabilitySha256=result['capabilitySha256'])))
if __name__=='__main__':main()

"""Separate durable observed owned-unit additions. Never infers acquisition dates.

Only complete, revisioned account snapshots can establish absence. Partial reads
are ignored; baseline inventory is deliberately not emitted as unlock events.
"""
import json, math, os, re, sqlite3, threading
from contextlib import closing
from pathlib import Path


class CantinaUnlockHistory:
 def __init__(self,path,character_definitions=None):
  self.path=Path(path);self.lock=threading.RLock()
  if character_definitions is None:
   catalogue=json.loads((Path(__file__).resolve().parents[1]/'assets/roster/catalogue.json').read_text(encoding='utf8'))
   character_definitions={key for key,row in catalogue['units'].items() if row.get('type')==1}
  self.characters=set(character_definitions)

 def observe(self,profile):
  code=str(profile.get('allyCode','')).replace('-','')
  revision=profile.get('snapshotRevision');at=profile.get('syncedAt');roster=profile.get('roster')
  if not re.fullmatch(r'\d{9}',code) or not isinstance(revision,str) or not revision or len(revision)>240:return None
  if type(at) not in (int,float) or not math.isfinite(at) or at<=0:return None
  if not isinstance(roster,list) or not roster or profile.get('rosterCount')!=len(roster) or profile.get('rosterPartial') or profile.get('inspectionCached'):return None
  definitions=[row.get('definition') for row in roster if isinstance(row,dict)]
  if len(definitions)!=len(roster) or any(not isinstance(d,str) or not re.fullmatch(r'[A-Za-z0-9_]+',d) for d in definitions) or len(set(definitions))!=len(definitions):return None
  with self.lock:
   self.path.parent.mkdir(parents=True,exist_ok=True)
   with closing(sqlite3.connect(self.path,timeout=3)) as db, db:
    db.execute('CREATE TABLE IF NOT EXISTS accounts(code TEXT PRIMARY KEY, at REAL, known TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS revisions(code TEXT, revision TEXT, PRIMARY KEY(code,revision))')
    db.execute('CREATE TABLE IF NOT EXISTS additions(seq INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, definition TEXT, observed REAL, revision TEXT, UNIQUE(code,definition))')
    db.execute('BEGIN IMMEDIATE')
    old=db.execute('SELECT at,known FROM accounts WHERE code=?',(code,)).fetchone()
    replay=db.execute('SELECT 1 FROM revisions WHERE code=? AND revision=?',(code,revision)).fetchone()
    if not replay and (not old or at>=old[0]):
     known=set(json.loads(old[1])) if old else set(definitions)
     if old:
      for definition in sorted(set(definitions)-known):
       db.execute('INSERT OR IGNORE INTO additions(code,definition,observed,revision) VALUES(?,?,?,?)',(code,definition,at,revision))
     known.update(definitions)
     db.execute('INSERT OR REPLACE INTO accounts VALUES(?,?,?)',(code,at,json.dumps(sorted(known))))
     db.execute('INSERT OR IGNORE INTO revisions VALUES(?,?)',(code,revision))
    rows=[r for r in db.execute('SELECT definition,observed,revision,seq FROM additions WHERE code=? ORDER BY seq DESC',(code,)) if r[0] in self.characters][:5]
    return dict(source='confirmed-owned-additions',baselineEstablished=True,events=[dict(definition=d,observedAt=t,revision=r,sequence=s) for d,t,r,s in rows])


_history=None
def record_snapshot(profile):
 global _history
 try:
  if _history is None:_history=CantinaUnlockHistory(Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'SWGoHBrowserCompanion'/'cantina-unlocks.sqlite3')
  return _history.observe(profile)
 except (OSError,ValueError,TypeError,sqlite3.Error):return None

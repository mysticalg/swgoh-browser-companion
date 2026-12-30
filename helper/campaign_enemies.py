"""Campaign enemy observations. Only encounter cells establish a victim's presence."""
import hashlib
import json
import os
import re
import threading
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from activities import MISSIONS, mission_key
from protocol import decode, first, text, native_session

CAMPAIGNS={'C01D':'Dark Side','C01L':'Light Side','C01H':'Cantina'}
_LOCK=threading.RLock()
_TOKEN=re.compile(r'[a-zA-Z0-9_\-]{1,160}')
# Invalidate observations when the local mission or category catalogue changes.
_REVISION=hashlib.sha256(b'enemy-cells-v1'+b''.join(Path(__file__).with_name(name).read_bytes()
    for name in ('activity-catalogue.json.gz','quest-combat-catalogue.json.gz'))).hexdigest()[:16]


def _identity(initial):
    value=first(decode(first(initial,2,b'')),19)
    if type(value) is int and value>0:return str(value)
    return ''


def _path(account):
    if not account or not os.environ.get('LOCALAPPDATA'):return None
    key=hashlib.sha256(('campaign:'+account).encode()).hexdigest()
    return Path(os.environ['LOCALAPPDATA'])/'SWGoHBrowserCompanion'/'campaign-enemies'/f'{key}.json'


def _categories(values):
    return sorted({s for s in values if isinstance(s,str) and _TOKEN.fullmatch(s)})


def _unit(base, tags, units):
    if not isinstance(base,str) or not _TOKEN.fullmatch(base):return None
    meta=units.get(base,{})
    categories=_categories(tags or meta.get('categories',[]))
    if not categories:return None
    return dict(base=base,name=meta.get('name',base),categories=categories)


def _composition(key, rows):
    return dict(id=key,campaign=MISSIONS[key]['campaign'],units=rows,
                categories=sorted({tag for row in rows for tag in row['categories']}))


def _encounter(data, units, squad, *, allow_flat=False):
    packet=decode(data)
    # Legacy, flat lists are accepted only for offline catalogue adapters.
    # Never scan a packet recursively. It also contains allies and definitions
    # for units which need not have appeared in any encounter.
    if allow_flat and set(packet)=={1,2} and all(isinstance(v,bytes) for vs in packet.values() for v in vs):
        allies={text(decode(v),2).split(':')[0] for v in decode(squad or b'').get(1,[])}
        tokens=[v.decode().split(':')[0] for vs in packet.values() for v in vs]
        return [_unit(base,[],units) for base in tokens if base in units and base not in allies]
    definitions={}
    for raw in packet.get(11,[]):
        definition=decode(raw)
        key=text(definition,1)
        if not key:continue
        if key in definitions:return []
        definitions[key]=(text(definition,26) or key.split(':')[0],[s.decode() for s in definition.get(34,[])])
    found=[]
    for raw in packet.get(4,[]):
        opponent=decode(first(decode(raw),1,b''))
        for cell in opponent.get(1,[]):
            identifier=text(decode(cell),2)
            if not identifier:continue
            base,tags=definitions.get(identifier,(identifier.split(':')[0],[]))
            unit=_unit(base,tags,units)
            if unit:found.append(unit)
    return found


@lru_cache(maxsize=32)
def _read(path, stamp):
    from questcombat import DATA
    saved=json.loads(path.read_text(encoding='utf8'))
    if saved.get('revision')!=_REVISION:return {}
    out={}
    for key,items in saved['missions'].items():
        if MISSIONS.get(key,{}).get('campaign') not in CAMPAIGNS:continue
        if not isinstance(items,list) or not 0<len(items)<=256:continue
        rows=[_unit(row['base'],row['categories'],DATA['units']) for row in items
              if isinstance(row,dict) and isinstance(row.get('categories'),list)]
        if rows and len(rows)==len(items) and all(rows):out[key]=_composition(key,rows)
    return out


def _load(account):
    path=_path(account)
    if path is None:return {}
    try:
        stat=path.stat()
        if stat.st_size>16*1024*1024:return {}
        return _read(path,(stat.st_mtime_ns,stat.st_size))
    except (OSError,ValueError,TypeError,AttributeError,KeyError,RecursionError):
        return {}


def _save(account, row):
    # Persist only public unit definitions and categories. No wire packets,
    # player names, squad instances, auth data or account numbers are saved.
    path=_path(account)
    if path is None:return
    with _LOCK:
        prior=_load(account)
        if prior.get(row['id'])==row:return
        catalogue={**prior,row['id']:row}
        missions={key:[dict(base=u['base'],categories=u['categories']) for u in entry['units']]
                  for key,entry in catalogue.items()}
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(f'.{os.getpid()}.tmp')
        try:
            tmp.write_text(json.dumps(dict(revision=_REVISION,missions=missions),separators=(',',':')),encoding='utf8')
            tmp.replace(path)
            _read.cache_clear()
        finally:
            tmp.unlink(missing_ok=True)


def capture(session, key, campaign, squad, data):
    """Observe an existing entry. Learning must never alter a battle's outcome."""
    if not data or campaign not in CAMPAIGNS or MISSIONS.get(key,{}).get('campaign')!=campaign:return None
    try:
        from questcombat import DATA
        native=native_session(session)
        rows=_encounter(data,DATA['units'],squad,allow_flat=not native)
        if not rows or not all(rows) or len(rows)>256:return None
        entry=_composition(key,rows)
        owner=_identity(getattr(session,'_initial',{}))
        if native and not owner:return None
        if getattr(session,'_campaign_enemy_owner',owner)!=owner:
            session._campaign_enemy_catalogue={}
        session._campaign_enemy_owner=owner
        catalogue=getattr(session,'_campaign_enemy_catalogue',{})
        catalogue[key]=entry
        session._campaign_enemy_catalogue=catalogue
        if native:
            try:_save(owner,entry)
            except OSError:pass
        return entry
    except (ValueError,TypeError,AttributeError,KeyError,IndexError,RecursionError):
        return None


def catalogue(initial, profile, session=None):
    account=_identity(initial)
    if account and account!=str(profile.get('allyCode') or '').replace('-',''):return {}
    rows=dict(_load(account)) if account else {}
    if session is not None:
        if getattr(session,'_campaign_enemy_owner',account)==account:
            rows.update(getattr(session,'_campaign_enemy_catalogue',{}))
    elif not account:
        rows.update(profile.get('_campaignEnemyCatalogue') or {})
    if not rows or (not account and 62 not in initial):return rows
    # Only use observations for nodes that the current account still has
    # three-starred. The planner independently checks cost, entry and squad.
    cleared={}
    for raw in initial.get(62,[]):
        state=decode(raw)
        if first(state,2)!=7:continue
        key=mission_key(decode(first(state,1,b'')))
        if key in rows:cleared[key]=rows[key]
    return cleared


def hint(link,initial):
    """A quest link is a suggestion, never evidence for an enemy category."""
    if not link or not isinstance(link,str):return None
    try:parsed=urlsplit(link)
    except ValueError:return None
    if parsed.scheme or parsed.netloc or parsed.path!='CAMPAIGN':return None
    ids=parse_qs(parsed.query).get('element_id',[])
    if len(ids)!=1:return None
    parts=ids[0].split(':')
    if len(parts)!=5 or parts[0] not in CAMPAIGNS:return None
    from questmissions import DIFFICULTIES
    from inbox import localize
    campaign,map_id,difficulty,node,mission=parts
    key=f'{campaign}:{map_id}:{node}:{DIFFICULTIES.get(difficulty)}:{mission}'
    entry=MISSIONS.get(key)
    if not entry:return None
    label=localize(entry['nameKey'])
    if not label:return None
    cleared=None
    for raw in initial.get(62,[]):
        state=decode(raw)
        if mission_key(decode(first(state,1,b'')))==key:
            cleared=first(state,2)==7
            break
    return dict(id=key,name=CAMPAIGNS[campaign]+' '+label+(' Hard' if difficulty=='HARD_DIFF' else ''),
                threeStar=cleared,source='quest-link')

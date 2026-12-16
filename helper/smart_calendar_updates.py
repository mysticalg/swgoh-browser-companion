"""Create a received login calendar from the matched public native definition.

DailyLoginTranslator15BFDF0 constructs a new DailyLoginDO even without an old
row; AddOrUpdateDailyLogin1974490 then inserts or replaces it. This projects
that same object into InitialData.daily_login20. Both native translators use
the same ordered BucketItem conversion and millisecond start/end inputs.
"""
import base64,gzip,hashlib,json
from pathlib import Path
from protocol import decode,text

_PAYLOAD=gzip.decompress(Path(__file__).with_name('calendar-catalogue.json.gz').read_bytes())
if hashlib.sha256(_PAYLOAD).hexdigest()!='f13530e6bbad9f74af931192e1bcaa83c49e10ce4ef01cf75d8aa095488e7a78':
 raise ValueError('Calendar native catalogue does not match its qualified source')
_SOURCE=json.loads(_PAYLOAD)
if _SOURCE.get('schema')!=1 or _SOURCE.get('metadataVersion')!='0.41.1:u2jN6QwBRbOQ6pG9gTnhpg':
 raise ValueError('Unsupported calendar native catalogue')
_DEFINITIONS={identity:base64.b64decode(raw,validate=True) for identity,raw in _SOURCE['definitions'].items()}

def create(update):
 """Return a fresh DailyLogin wire record; unknown definitions stay blocked.

Static fields/rewards come only from GameDataResponse4013. Status and timing
come only from this DailyLoginUpdate, with its protobuf scalar defaults.
Definition monthly/default rewards/expiry durations never invent deliveries.
 """
 if not isinstance(update,dict) or set(update)-set(range(1,8)):
  raise ValueError('Unsupported new calendar update')
 if any(len(values)!=1 for values in update.values()):raise ValueError('Ambiguous new calendar update')
 identity=text(update,1)
 if not identity or identity not in _DEFINITIONS:raise ValueError('Unknown calendar definition')
 for tag in range(2,8):
  values=update.get(tag,[])
  if values and (type(values[0]) is not int or not 0<=values[0]<2**64):raise ValueError('Malformed new calendar update')
  if tag in (4,7) and values and 2**32<=values[0]<2**64-2**31:raise ValueError('Malformed new calendar int32')
 if update.get(6,[0])[0] not in (0,1):raise ValueError('Malformed new calendar claimed status')
 definition=decode(_DEFINITIONS[identity])
 if text(definition,1)!=identity:raise ValueError('Mismatched calendar definition')
 calendar={9:list(update[1])}
 for source,target in ((2,1),(3,2),(5,7),(10,14)):
  if source in definition:calendar[target]=list(definition[source])
 for source,target in ((2,3),(3,4),(4,5),(5,6),(6,8),(7,19)):
  if source in update:calendar[target]=list(update[source])
 return calendar

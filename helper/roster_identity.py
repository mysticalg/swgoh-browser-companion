"""Project exact owned instance identities from the same held native snapshot."""
from protocol import decode,first,text


def attach(initial,profile):
 """No reads or writes outside the provided snapshot/profile; never invent IDs."""
 player=decode(first(initial,2,b''))
 if str(first(player,19,''))!=str(profile.get('allyCode','')):return False
 identities={};ambiguous=set()
 for raw in decode(first(initial,5,b'')).get(1,[]):
  unit=decode(raw);base=text(unit,2).split(':')[0];identity=text(unit,1)
  if not base or not identity or len(identity)>256 or any(ord(c)<32 for c in identity):continue
  if base in identities:ambiguous.add(base)
  identities[base]=(identity,text(unit,2))
 for row in profile.get('roster',[]):
  identity=identities.get(row.get('definition')) if row.get('definition') not in ambiguous else None
  if identity:row['instanceId'],row['definitionId']=identity
  else:row.pop('instanceId',None);row.pop('definitionId',None)
 return True

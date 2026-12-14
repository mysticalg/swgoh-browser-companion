"""Public membership metadata from the exact player's held native snapshot.

No account or guild request is made. Missing/ambiguous member records remain
unknown; display names and another member's leader role grant no authority.
"""
from protocol import decode,first,text

def membership(initial):
 value=decode(first(initial,40,b''));profile=decode(first(value,1,b''));guild_id=text(profile,1);player_id=text(initial,1)
 rows=[]
 if guild_id and player_id:
  try:
   for raw in value.get(2,[]):
    row=decode(raw)
    if text(row,1)==player_id:rows.append(row)
  except (ValueError,TypeError):return dict(guildId=guild_id,guildMemberLevel=None)
 role=first(rows[0],4,2) if guild_id and len(rows)==1 else None
 if type(role) is not int or role not in range(6):role=None
 return dict(guildId=guild_id,guildMemberLevel=role)

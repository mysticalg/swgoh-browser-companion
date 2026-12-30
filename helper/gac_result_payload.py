"""PvP final opponent states for the existing client-reported victory route.

This serializes a declared result, not simulated turns or earned banners.
Defeated identities come from the exact entered native squad and must match
the selected defense's definitions. Unknown player health is omitted. Saved
native match/quest observations alone establish progress.
"""
from collections import Counter
from protocol import decode,first,text,field

def cells(squad):return [decode(r) for r in decode(squad).get(1,[])]
def definition(cell):return text(cell,2) or text(decode(first(cell,6,b'')),13)

def victory(packet,target):
 data=decode(packet);encounters=[decode(r) for r in data.get(4,[])]
 if type(first(data,1)) is not int or type(first(data,10)) is not int or len(encounters)!=1:
  raise ValueError('Grand Arena result requires one entered native encounter')
 entered=cells(first(encounters[0],1,b''));expected=cells(target.get('squad') or b'');identities=[text(c,1) for c in entered]
 if (not 1<=len(entered)<=5 or not all(identities) or len(set(identities))!=len(identities)
     or not all(definition(c) for c in entered+expected)
     or Counter(definition(c) for c in entered)!=Counter(definition(c) for c in expected)):
  raise ValueError('Grand Arena result enemy cells differ from the entered defense')
 # Tournament scoring reads final PvP opponent states; a generic PvE
 # completion without these leaves the native defense available.
 opponents=b''.join(field(5,field(1,identity)+field(5,'0')+field(8,0)+field(9,'0')+field(16,0)+field(15,1)) for identity in identities)
 state=field(3,first(data,10))+field(4,packet)+opponents
 return field(2,state)+field(3,1)+field(7,9)+field(13,1)

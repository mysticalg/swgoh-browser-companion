"""Native small-list effect application sort (0.41.1), after chance prepass.

List.Sort37995D0 -> ArraySort36DED90 -> entry1D5DF0 -> IntroSort36DF0A0.
Comparator13E0C20 reads UnitDefinitionDO.SquadPositionPriority(int32).
The three-element sorting network is not stable for equal priorities.
"""
class UnsupportedEffectOrder(ValueError):pass

def sort_targets(targets,priorities):
 """Return the concrete module order; do not reorder prior chance draws.

 Original insertion-sort branch verified only for lists up to16 elements.
 Priorities must come from the actual returned UnitDef field79, not slots.
 A native priority0 is a real protobuf default; missing definition is unknown.
 """
 rows=list(targets)
 if len(rows)>16:raise UnsupportedEffectOrder('Native effect introsort for more than16 targets is not verified')
 if len(rows)!=len(set(rows)):raise UnsupportedEffectOrder('Duplicate native effect targets are not verified')
 if len(rows)<=1:return rows
 for id in rows:
  value=priorities.get(id)
  if type(value)!=int or not -(1<<31)<=value<1<<31:raise UnsupportedEffectOrder('Native squad-position priority is absent/invalid: '+str(id))
 def swap(a,b):
  if priorities[rows[a]]>priorities[rows[b]]:rows[a],rows[b]=rows[b],rows[a]
 if len(rows)==2:swap(0,1)
 elif len(rows)==3:
  swap(0,1);swap(0,2);swap(1,2)
 else:
  for index in range(1,len(rows)):
   value=rows[index];position=index-1
   while position>=0 and priorities[value]<priorities[rows[position]]:
    rows[position+1]=rows[position];position-=1
   rows[position+1]=value
 return rows

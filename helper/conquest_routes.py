"""Plan native map paths with reciprocal exclusions; alternate branches add no cards."""
from functools import lru_cache
import re

def column(node):return int(re.search(r'\d+',node)[0])

def route(sector,graph,done=()):
 nodes={n['id']:n for n in sector['nodes']};done=set(done)
 if not graph or any(n not in graph for n in nodes):return None
 finish={n['id'] for n in nodes.values() if n.get('finishSector')}
 if not finish:return None
 conflicts={n:set(graph[n].get('exclude',[])) for n in nodes}
 for n in nodes:
  for other in tuple(conflicts[n]):
   if other in conflicts:conflicts[other].add(n)
 blocked=set().union(*(conflicts.get(n,set()) for n in done)) if done else set()
 @lru_cache(None)
 def walk(node,blocked):
  if node not in nodes or node in blocked:return None
  meta=nodes[node]
  if meta.get('unlockRequirementId'):return None
  gain=(int(meta['type'] in (1,5)),int(meta.get('style')==2 and meta['type'] in (1,5)))
  if node in finish:return gain,(node,)
  blocked=set(blocked)|conflicts[node]
  choices=[]
  for following in graph[node].get('next',[]):
   if following not in nodes or column(following)<=column(node):continue
   future=tuple(sorted(n for n in blocked if column(n)>=column(following)))
   result=walk(following,future)
   if result:choices.append(((gain[0]+result[0][0],gain[1]+result[0][1]),(node,)+result[1]))
  return max(choices,key=lambda r:(r[0],tuple(reversed(r[1])))) if choices else None
 if done&finish:return (0,0),()
 latest=max(map(column,done),default=-1)
 starts={n for previous in done if column(previous)==latest for n in graph.get(previous,{}).get('next',[])} if done else {'N0A'}
 choices=[walk(n,tuple(sorted(blocked))) for n in sorted(starts) if n not in done]
 return max((r for r in choices if r),key=lambda r:(r[0],tuple(reversed(r[1]))),default=None)

def battle_maximum(sectors,paths):
 values=[route(s,paths.get(s.get('prefab'))) for s in sectors]
 return sum(r[0][0]*3 for r in values) if values and all(r is not None for r in values) else None

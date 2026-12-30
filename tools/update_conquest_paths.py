"""Extract exact forward/exclusion links from cached native Conquest prefabs.

Run with: uv run --with UnityPy python tools/update_conquest_paths.py
"""
import gzip,hashlib,json,re
from pathlib import Path
import UnityPy

def extract(path):
 env=UnityPy.load(str(path));trees={o.path_id:o.read_typetree() for o in env.objects if o.type.name in ('GameObject','MonoBehaviour')}
 nodes={id:t for id,t in trees.items() if '_forwardConnections' in t}
 names={id:re.search(r'\[(N\d+[A-Z]+)\]',trees[t['m_GameObject']['m_PathID']]['m_Name'])[1] for id,t in nodes.items()}
 graph={}
 for id,t in nodes.items():
  forward=[]
  for ref in t['_forwardConnections']:
   edge=trees[ref['m_PathID']];target=edge['_endNode']['m_PathID']
   if edge['_startNode']['m_PathID']!=id or edge['_endNodeID']!=names[target]:raise ValueError('Native connection identity mismatch')
   forward.append(names[target])
  graph[names[id]]=dict(next=sorted(forward),exclude=sorted(names[r['m_PathID']] for r in t['_exclusionNodes']))
 if len(graph)!=len(nodes) or 'N0A' not in graph:raise ValueError('Duplicate/missing native node IDs')
 return graph

if __name__=='__main__':
 cache=Path.home()/'AppData/LocalLow/Unity/Electronic Arts_SWGoH';out=Path(__file__).resolve().parents[1]/'helper'
 with gzip.open(out/'conquest-paths.json.gz','rt') as f:graphs=json.load(f)
 sources={}
 for name in ('conquest_map_layout_legendary_path','conquest_map_layout_legendary_path_treasurenode','conquest_map_layout_legendary_path_treasurenode_x2','conquest_map_layout_legendary_path_treasurenode_x3'):
  path=max((cache/name).rglob('__data'),key=lambda p:p.stat().st_mtime);graph=extract(path);key='ui.'+name
  canonical=lambda g:{n:{k:sorted(v) for k,v in row.items()} for n,row in g.items()}
  if key in graphs and canonical(graphs[key])!=graph:raise ValueError('Existing native path extraction changed: '+key)
  graphs.setdefault(key,graph);sources[key]=dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),nodes=len(graph))
 temporary=out/'conquest-paths.tmp'
 with gzip.open(temporary,'wt',encoding='utf8') as f:json.dump(graphs,f,separators=(',',':'))
 temporary.replace(out/'conquest-paths.json.gz');(out/'conquest-paths-source.json').write_text(json.dumps(sources,indent=2),encoding='utf8')
 print(json.dumps({k:v['nodes'] for k,v in sources.items()}))

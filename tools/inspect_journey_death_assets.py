"""Bounded read-only cached prefab audit against a verified original actor.
No live cache selection, renderer-job assertion or account calls are performed.
"""
import argparse,hashlib,json,sys
from pathlib import Path
import UnityPy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_character_death_profile import profile_for
STATES={'Start Death','Check Play Death','Play Death','Play Death Fade','Dead Idle'}

def inspect(path):
    path=Path(path)
    if path.name!='__data' or not path.is_file() or path.stat().st_size>20_000_000:raise ValueError('An explicit bounded cached __data file is required')
    digest=hashlib.sha256(path.read_bytes()).hexdigest();env=UnityPy.load(str(path));actors=[];components=[];objects={o.path_id:o for o in env.objects}
    for obj in env.objects:
        if obj.type.name!='MonoBehaviour':continue
        row=obj.read_typetree()
        if 'fsmTemplate' in row:actors.append((obj.path_id,row))
        if '_suppressDeathSequence' in row:components.append((obj.path_id,row))
    prefab=path.parent.parent.name
    containers=[obj for name,obj in env.container.items() if name.endswith('/unit.'+prefab+'.prefab')]
    if len(containers)!=1:raise ValueError('Native bundle container does not identify one actor prefab')
    # Pirate also embeds ATSTBrain/projectile FSMs. Bind the CharacterFsm
    # and component to the exact container GameObject, never an arbitrary
    # first FSM or a similarly named nested object.
    root_id=containers[0].path_id
    actors=[item for item in actors if item[1]['m_GameObject']['m_PathID']==root_id]
    components=[item for item in components if item[1]['m_GameObject']['m_PathID']==root_id]
    if len(actors)!=1 or len(components)!=1:raise ValueError('Ambiguous root actor/component definitions')
    fsm_id,actor=actors[0];component_id,component=components[0];template=actor['fsmTemplate']
    if template!={'m_FileID':0,'m_PathID':8810988801860962172}:raise ValueError('Unsupported embedded CharacterFsm identity')
    if actor['m_GameObject']!=component['m_GameObject']:raise ValueError('FSM and unit component do not share their actor')
    if objects[template['m_PathID']].read_typetree()['m_Name']!='CharacterFsm':raise ValueError('Template is not CharacterFsm')
    states={s['name']:dict(transitions=s['transitions'],actionData=s['actionData']) for s in actor['fsm']['states'] if s['name'] in STATES}
    if set(states)!=STATES:raise ValueError('Death-control state coverage is incomplete')
    globals=[t for t in actor['fsm']['globalTransitions'] if t['fsmEvent']['name']=='PlayDeath']
    if len(globals)!=1 or globals[0]['toState']!='Start Death':raise ValueError('Original PlayDeath entry transition is absent')
    variables=actor['fsm']['variables'];floats={v['name']:v['value'] for v in variables['floatVariables'] if v['name'] in ('DeathDissolveWait','DeathDissolveTime')};booleans={v['name']:v['value'] for v in variables['boolVariables'] if v['name']=='PlayDeathSequence'}
    control=dict(dataVersion=actor['fsm']['dataVersion'],states=states,globalDeath=globals,floats=floats,booleans=booleans,suppress=component['_suppressDeathSequence'])
    return dict(prefab=path.parent.parent.name,sha256=digest,fsmPathId=fsm_id,componentPathId=component_id,control=control)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--baseline',required=True);parser.add_argument('--asset',action='append',required=True);args=parser.parse_args()
    if len(args.asset)>8:raise SystemExit('At most8 explicit assets per bounded audit')
    baseline=inspect(args.baseline);profile_for(baseline['prefab'],baseline['sha256'])
    rows=[]
    for source in args.asset:
        row=inspect(source)
        if row['control']!=baseline['control']:raise ValueError('Death-control data differs for '+row['prefab'])
        row.pop('control');row.update(exactControlMatch=True,rendererJobsVerified=False,liveRevisionSelected=False);rows.append(row)
    print(json.dumps(dict(baselineSha256=baseline['sha256'],assets=rows,scope='Exact actor death-state actions/transitions, globals, named initial timings and suppression; not live actor state, revision selection or whole encounters.')))

if __name__=='__main__':main()

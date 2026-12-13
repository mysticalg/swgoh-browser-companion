"""Authored renderer visibility/no-target context for the old all-vertex metric."""
from roster_room_loop_playback_probe import *
def main():
 c=read(OUT/'catalogue.json');rows={}
 for key,r in c['cases'].items():
  m=read(ROOT/r['dependencies']['metadata']['file']);s=source.source(m);renderers=[]
  for o in s['objects']:
   if o.type.name not in ['MeshRenderer','SkinnedMeshRenderer']:continue
   rr=o.read();go=rr.m_GameObject.read();tid=next(tid for tid,t in s['trs'].items() if t.m_GameObject.m_PathID==go.object_reader.path_id)
   renderers.append(dict(id=str(o.path_id),name=go.m_Name,type=o.type.name,sourceTransformId=str(tid),authoredRendererEnabled=rr.m_Enabled,authoredHierarchyActive=s['ids'][tid]['active'],serializedSha256=sha(o.get_raw_data())))
  states=m.get('sourceRendererStates');rows[key]=dict(renderers=renderers,originalNoTargetChannels=m['unboundChannels'],sourceCoverage=m.get('sourceCoverage'),rendererCurveChannels=states['channels'] if states else [],rendererCurveFirst=states['frames'][0] if states else [],rendererCurveLast=states['frames'][-1] if states else [],metricsPolicy='Prior maximum covers every exported mesh, regardless of current visibility. Authored renderer flags/curves are source facts; no live UI/FSM visibility or prop categorization is guessed.',rootMotion=dict(animatorApplyRootMotion=r['animator']['m_ApplyRootMotion'],hasGenericRootTransform=r['serializedClipFlags'].get('m_HasGenericRootTransform'),hasMotionFloatCurves=r['serializedClipFlags'].get('m_HasMotionFloatCurves'),sourceRootTransformId=m['basis']['rootTransformId'],sourceRootWorldMatrix=m['basis']['nativeRootWorldMatrix'],rootPrefixAndReflectionOwner='parent; unchanged'))
 write(OUT/'source/visibility-bindings.json',rows);print(json.dumps(dict(cases=len(rows),authoredDisabled=sum(not p['authoredRendererEnabled'] or not p['authoredHierarchyActive'] for r in rows.values() for p in r['renderers']),noTargetChannels=sum(len(r['originalNoTargetChannels']) for r in rows.values()),rendererCurveCases=[k for k,r in rows.items() if r['rendererCurveChannels']])))
if __name__=='__main__':main()

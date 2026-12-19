"""Daily sequence with an explicit ordinary-credit policy; no work runs on import."""
import activities,free_rewards,credit_policy
def run(session,payload,progress):
 if set(payload)-{'creditLimit'}:raise ValueError('Unknown daily spending setting')
 limit=credit_policy.validate(payload.get('creditLimit',credit_policy.FULL),1)
 profile,results=activities.run_resource_dailies(session,lambda rows:progress(dict(results=list(rows),running=True)),credit_limit=limit)
 if any(r.get('status')=='unverified' for r in results):return profile,dict(results=results,running=False,error='Daily action could not be verified; stopped without retrying')
 for callback in (activities.run_challenge_dailies,activities.run_arena_daily,activities.run_coliseum_daily,activities.run_galactic_war_daily):
  profile,extra=callback(session);results+=extra
  progress(dict(results=list(results),running=True))
  if any(r.get('status')=='unverified' for r in extra):return profile,dict(results=results,running=False,error='Daily action could not be verified; stopped without retrying')
 profile,claims=free_rewards.claim_all_free(session)
 return profile,dict(results=results,creditLimit=limit,claims=claims,running=False,error=claims.get('error'))

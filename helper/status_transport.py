"""Opt-in compact status RESPONSE projection; no game/session/state operations.

Install outermost after existing GET/reply enrichers. The legacy handler remains
responsible for host/origin checks and gathering the one authoritative snapshot.
"""
from urllib.parse import urlsplit, parse_qs
from functools import lru_cache

VERSION = 1
COMPACT_VIEW = 'compact-v1'
OMITTED_MARKER = '_statusOmittedV1'
# These are historical DETAIL snapshot arrays, never confirmed live profiles.
_DETAIL_SNAPSHOTS = frozenset(('remaining', 'conditions', 'objectives'))
_PROTECTED = frozenset(('profile', 'roster', 'currencies', 'energy', 'inventoryItems', 'questToasts', 'progress', 'operationProgress', 'operationLog', 'reason', 'reasons'))


@lru_cache(maxsize=256)
def _protected(key):
 if not isinstance(key, str):
  return False
 lower = key.lower()
 return key in _PROTECTED or any(part in lower for part in ('reward', 'receipt', 'claim', 'delta', 'diagnostic', 'failure', 'error', 'progress', 'profile', 'roster', 'resource', 'energy', 'currenc', 'inventory', 'questtoast', 'confirmed'))


@lru_cache(maxsize=256)
def _evidence_key(key):
 if not isinstance(key, str):
  return False
 lower = key.lower()
 return any(part in lower for part in ('receipt', 'diagnostic', 'loggedclaim', 'rewarditem', 'transaction')) or lower in ('eventid', 'claimid', 'error', 'failure')


def _contains_receipt_or_failure(value):
 # A future historical collection may hold an authoritative grant/diagnostic
 # rather than display-only objective metadata. Keep that unknown layout whole.
 stack = [value]
 while stack:
  node = stack.pop()
  if isinstance(node, dict):
   for key, child in node.items():
    if _evidence_key(key) and child not in (None, '', [], {}):
     return True
    if isinstance(child, (dict, list)):
     stack.append(child)
  elif isinstance(node, list):
   stack.extend(node)
 return False


def _historical_result(value, totals):
 # Missing, null, numeric false-like and ongoing results are NOT terminal proof.
 if not isinstance(value, dict) or value.get('running') is not False:
  return value

 def visit(node, in_details=False, detail_labels=False):
  if isinstance(node, list):
   changed = [visit(row, in_details) for row in node]
   return changed if any(a is not b for a, b in zip(changed, node)) else node
  if not isinstance(node, dict) or node.get('running') is True or OMITTED_MARKER in node:
   return node
  out = node
  omitted = []
  for key, child in node.items():
   if not detail_labels and _protected(key):
    continue
   # Do not strip scalar remaining counts, nulls, authoritative top-profile
   # objectives, or result rows. Details logs/reward ancestry remain intact.
   if isinstance(child, (list, dict)) and (key in ('remaining', 'conditions') or key == 'objectives' and in_details) and not _contains_receipt_or_failure(child):
    if out is node:
     out = dict(node)
    del out[key]
    omitted.append(key)
    totals[key] = totals.get(key, 0) + 1
   else:
    replacement = visit(child, in_details or key == 'details', key == 'details' and isinstance(child, dict))
    if replacement is not child:
     if out is node:
      out = dict(node)
     out[key] = replacement
  if omitted:
   out[OMITTED_MARKER] = dict(schema=VERSION, fields=omitted, historical=True,
                            fullRequired=True, availableAt='/api/status')
  return out
 return visit(value)


def status_response(snapshot, *, compact=False):
 """Shallow-copy changed historical branches only; never edit the input state.

 Full keeps every legacy field/value. Both advertise the optional projection.
 Unknown pre-existing metadata is left untouched rather than overwritten.
 """
 if not isinstance(snapshot, dict):
  return snapshot
 if 'statusTransport' in snapshot:
  return snapshot
 out = dict(snapshot)
 omissions = {}

 def project_run(run):
  if not isinstance(run, dict) or not isinstance(run.get('accounts'), list):
   return run
  accounts = run['accounts']
  changed = []
  for account in accounts:
   if isinstance(account, dict) and isinstance(account.get('result'), dict):
    result = _historical_result(account['result'], omissions)
    changed.append(dict(account, result=result) if result is not account['result'] else account)
   else:
    changed.append(account)
  return dict(run, accounts=changed) if any(a is not b for a, b in zip(changed, accounts)) else run

 if compact:
  if 'multiRun' in snapshot:
   out['multiRun'] = project_run(snapshot['multiRun'])
  if isinstance(snapshot.get('accountRuns'), dict):
   out['accountRuns'] = {key: project_run(run) for key, run in snapshot['accountRuns'].items()}
  if isinstance(snapshot.get('actionResults'), dict):
   out['actionResults'] = {key: _historical_result(value, omissions) for key, value in snapshot['actionResults'].items()}
 out['statusTransport'] = dict(schema=VERSION, view=COMPACT_VIEW if compact else 'full',
  capabilities=dict(compactV1=True), fullPath='/api/status', omittedHistoricalSnapshots=omissions,
  detailCoverage='historical-detail-snapshots-omitted' if omissions else 'full')
 return out


def install(handler_class=None):
 """Wrap the existing endpoint; install AFTER account/control/status enrichers.

 The existing original handler still performs authentication/origin/host checks.
 No HTTP listener, poller, job, refresh, retry or backend mutation is created.
 """
 if handler_class is None:
  import sys
  server = sys.modules.get('__main__')
  if not hasattr(server, 'Handler'):
   return False
  handler_class = server.Handler
 if handler_class.__dict__.get('_status_transport_version') == VERSION:
  return False
 original = handler_class.do_GET

 def do_GET(self):
  parsed = urlsplit(self.path)
  query = parse_qs(parsed.query, keep_blank_values=True)
  compact = parsed.path == '/api/status' and query == {'view': [COMPACT_VIEW]} and not parsed.fragment
  legacy = self.path == '/api/status'
  if not compact and not legacy:
   return original(self)
  path, reply = self.path, self.reply

  def projected(data, code=200):
   if code == 200 and isinstance(data, dict) and 'savedAccounts' in data:
    data = status_response(data, compact=compact)
   return reply(data, code)
  self.reply = projected
  self.path = '/api/status'
  try:
   return original(self)
  finally:
   self.path, self.reply = path, reply
 handler_class.do_GET = do_GET
 handler_class._status_transport_version = VERSION
 return True


def benchmark(snapshot):
 """Aggregate size/timing only. Never return native values or account IDs."""
 import json
 import time
 wire = lambda data: len(json.dumps(data).encode())
 started = time.perf_counter()
 compact = status_response(snapshot, compact=True)
 elapsed = (time.perf_counter() - started) * 1000
 full_bytes, compact_bytes = wire(snapshot), wire(compact)
 return dict(originalBytes=full_bytes, compactBytes=compact_bytes,
  savedBytes=full_bytes-compact_bytes, reductionPercent=(1-compact_bytes/full_bytes)*100 if full_bytes else 0,
  projectionMs=elapsed, omittedHistoricalSnapshots=compact.get('statusTransport', {}).get('omittedHistoricalSnapshots', {}),
  topLevelBytes=sorted([dict(field=key, bytes=wire(value)) for key, value in snapshot.items()], key=lambda row: -row['bytes'])[:12],
  qualification='Offline supplied snapshot only; size projection is not game RPC throughput or live network latency')

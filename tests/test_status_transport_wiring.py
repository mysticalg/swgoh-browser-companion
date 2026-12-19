"""Execute the actual owner install statements with an isolated fake handler.

No server module import, listener, helper reload, session or account requests.
"""
import ast,copy,sys,types,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import status_transport

ROOT=Path(__file__).resolve().parents[1]


class StatusOwnerWiringTests(unittest.TestCase):
 def test_real_bootstrap_and_idle_reload_install_outer_projection_after_stream(self):
  for owner in ('server.py','actions.py'):
   with self.subTest(owner=owner):
    tree=ast.parse((ROOT/'helper'/owner).read_text(encoding='utf8'))
    statements=tree.body
    if owner=='server.py':statements=next(node.body for node in tree.body if isinstance(node,ast.If) and ast.unparse(node.test)=="__name__ == '__main__'")
    start=next(i for i,node in enumerate(statements) if isinstance(node,ast.Expr) and 'operation_log_stream' in ast.unparse(node) and '.install()' in ast.unparse(node))
    end=next(i for i,node in enumerate(statements[start+1:],start+1) if isinstance(node,ast.Expr) and 'status_transport' in ast.unparse(node) and '.install()' in ast.unparse(node))
    events=[];payload=dict(savedAccounts=[],multiRun=dict(accounts=[dict(result=dict(running=False,details={'Quest':dict(remaining=[dict(id='historical')])}))]))
    class Handler:
     def __init__(self,path):self.path=path;self.output=None
     def reply(self,data,code=200):self.output=(data,code)
     def do_GET(self):return self.reply(copy.deepcopy(payload)) if self.path=='/api/status' else self.reply({},404)
    def stream_install():
     events.append('stream');prior=Handler.do_GET
     def get(instance):
      reply=instance.reply
      def enriched(data,code=200):return reply(dict(data,operationStream=dict(supported=True)),code)
      instance.reply=enriched
      try:return prior(instance)
      finally:instance.reply=reply
     Handler.do_GET=get
    def transport_install():events.append('transport');return status_transport.install()
    modules={'operation_log_stream':types.SimpleNamespace(install=stream_install),'status_transport':types.SimpleNamespace(install=transport_install)}
    namespace={'operation_log_stream':modules['operation_log_stream'],'importlib':types.SimpleNamespace(reload=lambda value:value),'__builtins__':dict(vars(__import__('builtins')),__import__=lambda name,*a,**kw:modules[name])}
    with patch.dict(sys.modules,{'__main__':types.SimpleNamespace(Handler=Handler)}):exec(compile(ast.Module(body=statements[start:end+1],type_ignores=[]),owner,'exec'),namespace)
    self.assertEqual(events,['stream','transport'])
    full=Handler('/api/status');full.do_GET();self.assertEqual(full.output[0]['statusTransport']['view'],'full');self.assertEqual(full.output[0]['multiRun'],payload['multiRun'])
    compact=Handler('/api/status?view=compact-v1');compact.do_GET();self.assertEqual(compact.output[0]['operationStream'],dict(supported=True));self.assertEqual(compact.output[0]['statusTransport']['view'],'compact-v1');self.assertNotIn('remaining',compact.output[0]['multiRun']['accounts'][0]['result']['details']['Quest'])


if __name__=='__main__':unittest.main()

import os,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import runtime_config as config

class RuntimeConfigTests(unittest.TestCase):
 def test_local_defaults(self):
  self.assertEqual(config.validate({}),dict(server=False,port=5185))
 def test_private_explicit(self):
  with tempfile.TemporaryDirectory() as directory:
   env=dict(SWGOH_SERVER_MODE='1',SWGOH_PUBLIC_ORIGIN='https://private.invalid',SWGOH_PRIVATE_DATA_DIR=directory)
   self.assertEqual(config.validate(env),dict(server=True,port=18865,origin='https://private.invalid',data=Path(directory).resolve()))
 def test_fail_closed_origin_and_storage(self):
  for origin in ('','http://private.invalid','https://private.invalid/','https://a@private.invalid','https://private.invalid?q=1','https://private.invalid#x','https://private.invalid:123'):
   with self.assertRaises((RuntimeError,ValueError)):config.private_origin(dict(SWGOH_SERVER_MODE='1',SWGOH_PUBLIC_ORIGIN=origin))
  for value in ('','relative',str(Path(config.__file__).resolve().parents[1]/'dist'/'private')):
   with self.assertRaises(RuntimeError):config.data_directory(dict(SWGOH_SERVER_MODE='1',SWGOH_PUBLIC_ORIGIN='https://private.invalid',SWGOH_PRIVATE_DATA_DIR=value))
 def test_port(self):
  for value in ('0','80','65536','-1','5185junk'):
   with self.assertRaises(RuntimeError):config.port({'SWGOH_PORT':value})

if __name__=='__main__':unittest.main()

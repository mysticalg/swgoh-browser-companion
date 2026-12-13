"""Static dependency check. Does NOT import/construct Reader or call any service."""
import argparse,importlib.util,json,os,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--helper-root',required=True);a=p.parse_args();root=Path(a.helper_root)
result={'windows':os.name=='nt','python':sys.version.split()[0],'cryptography':importlib.util.find_spec('cryptography') is not None,'readerSourcePresent':(root/'session_reader.py').is_file(),'protocolSourcePresent':(root/'protocol.py').is_file(),'gameCapturePerformed':False,'networkRequests':0}
print(json.dumps(result));sys.exit(0 if all(result[k] for k in ('windows','cryptography','readerSourcePresent','protocolSourcePresent')) else 1)

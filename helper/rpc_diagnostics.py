"""Retain safe RPC rejection context without payloads, credentials or retries."""
import re

def failure_context(failure):
 result={}
 service=getattr(failure,'rpc_service',None)
 method=getattr(failure,'rpc_method',None)
 if all(isinstance(v,str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,95}',v) for v in (service,method)):
  result['request']=service+'.'+method
 code=getattr(failure,'code',None)
 if type(code) is int and 0<=code<=2147483647:result['responseCode']=code
 return result

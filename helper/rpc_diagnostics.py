"""Retain safe RPC rejection context without payloads, credentials or retries."""
import re,socket,ssl,urllib.error,errno

def failure_context(failure):
 result={}
 service=getattr(failure,'rpc_service',None)
 method=getattr(failure,'rpc_method',None)
 if all(isinstance(v,str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,95}',v) for v in (service,method)):
  result['request']=service+'.'+method
 code=getattr(failure,'code',None)
 if isinstance(failure,urllib.error.HTTPError):
  if type(code) is int and 100<=code<=599:result['httpStatus']=code
 elif type(code) is int and 0<=code<=2147483647:result['responseCode']=code
 phase=getattr(failure,'rpc_transport_phase',None)
 if phase in ('connect-or-send','response-read'):result['transportPhase']=phase
 reason=failure.reason if isinstance(failure,urllib.error.URLError) else failure
 kinds=[(urllib.error.HTTPError,'http-error'),(socket.gaierror,'dns-lookup'),(ssl.SSLCertVerificationError,'tls-certificate'),(ssl.SSLError,'tls-handshake'),(TimeoutError,'timeout'),(ConnectionResetError,'connection-reset'),(ConnectionRefusedError,'connection-refused'),(ConnectionAbortedError,'connection-aborted'),(BrokenPipeError,'broken-pipe')]
 kind='http-error' if isinstance(failure,urllib.error.HTTPError) else next((label for cls,label in kinds if isinstance(reason,cls)),None)
 if kind is None and isinstance(reason,OSError) and reason.errno in (errno.ENETUNREACH,errno.EHOSTUNREACH):kind='network-unreachable'
 if kind is None and isinstance(failure,urllib.error.URLError):kind='url-open-error'
 if kind:
  result['transportKind']=kind
  for name in ('errno','winerror'):
   value=getattr(reason,name,None)
   if type(value) is int and abs(value)<=2147483647:result[name]=value
 return result

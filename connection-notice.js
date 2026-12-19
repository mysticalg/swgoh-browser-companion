/** Status-driven link notices. No DOM, storage, events, timers or requests. */
export function createConnectionNotice({now=Date.now,ttlMs=8000}={}){
  if(typeof now!=='function'||!Number.isFinite(ttlMs)||ttlMs<=0)throw new TypeError('Choose a clock and positive notice lifetime');
  let phase='idle',runningCode='',active=null,lastTime=-Infinity;
  const stamps=new Set();
  const code=value=>typeof value==='string'&&/^\d{9}$/.test(value)?value:Number.isSafeInteger(value)&&value>=100000000&&value<=999999999?String(value):'';
  const clock=()=>{const value=now();if(!Number.isFinite(value))throw new TypeError('The notice clock must be finite');lastTime=Math.max(lastTime,value);return lastTime;};
  const shape=value=>{
    if(!value||typeof value!=='object'||Array.isArray(value))return null;
    if(typeof value.running!=='boolean')return null;
    if(value.ok!==undefined&&typeof value.ok!=='boolean'||value.queued!==undefined&&typeof value.queued!=='boolean'||value.cancelled!==undefined&&typeof value.cancelled!=='boolean')return null;
    if(value.name!==undefined&&typeof value.name!=='string'||value.allyCode!==undefined&&!code(value.allyCode))return null;
    if(value.cancelled)return {kind:'idle'};
    if(value.running){
      if(value.ok!==undefined||typeof value.message!=='string'||!value.message.trim())return null;
      return {kind:'running',value};
    }
    if(value.ok===false){
      if(typeof value.error!=='string'||!value.error.trim())return null;
      return {kind:'error',value};
    }
    if(value.ok===true){
      if(!code(value.allyCode)||typeof value.message!=='string'||!value.message.trim()||value.error!==undefined&&value.error!==null)return null;
      return {kind:'success',value};
    }
    return {kind:'idle'};
  };
  const notice=(kind,value)=>({kind,message:kind==='error'?value.error:value.message,
    ...(value.name!==undefined?{name:value.name}:{}),...(value.allyCode!==undefined?{allyCode:value.allyCode}:{}),
    ...(value.queued!==undefined?{queued:value.queued}:{}),...(kind==='error'?{error:value.error}:{})});
  const completedAt=value=>{
    // Explicit timestamp contracts only. Current legacy status has neither.
    if(value.completedAtMs!==undefined)return Number.isFinite(value.completedAtMs)&&value.completedAtMs>0?value.completedAtMs:null;
    if(value.completedAt!==undefined)return Number.isFinite(value.completedAt)&&value.completedAt>0?value.completedAt*1000:null;
    return null;
  };
  const signature=value=>JSON.stringify([code(value.allyCode),value.name,value.message,value.queued]);
  const remember=key=>{stamps.add(key);while(stamps.size>32)stamps.delete(stamps.values().next().value);};
  function read(linkStatus,{accountCode,runActive}={}){
    const time=clock(),parsed=shape(linkStatus),scope=code(accountCode);
    const invalidScope=accountCode!==undefined&&accountCode!==null&&accountCode!==''&&!scope;
    if(active&&time>=active.until)active=null;
    if(!parsed||parsed.kind==='idle'){phase='idle';runningCode='';active=null;return null;}
    const value=parsed.value,account=code(value.allyCode);
    if(parsed.kind==='running'){
      if(phase!=='running')runningCode=account;
      else if(account&&runningCode&&account!==runningCode)runningCode=account;
      phase='running';active=null;
      return invalidScope||scope&&account&&scope!==account?null:notice('running',value);
    }
    if(parsed.kind==='error'){
      phase='error';runningCode='';active=null;
      return invalidScope||scope&&account&&scope!==account?null:notice('error',value);
    }
    const edge=phase==='running'&&(!runningCode||!account||runningCode===account);
    const stamp=completedAt(value),stampKey=stamp===null?'':JSON.stringify([account,stamp]);
    const recent=stamp!==null&&stamp<=time&&time-stamp<ttlMs;
    const freshStamp=recent&&!stamps.has(stampKey),key=signature(value);
    if(value.queued===true&&runActive===false){
      if(stampKey)remember(stampKey);
      phase='success';runningCode='';active=null;return null;
    }
    if(edge||freshStamp){
      active={key,until:edge?time+ttlMs:stamp+ttlMs,notice:notice('success',value)};
    }else if(active&&active.key!==key)active=null;
    if(stampKey)remember(stampKey);
    phase='success';runningCode='';
    if(!active||invalidScope||scope&&account&&scope!==account)return null;
    return {...active.notice};
  }
  function reset(){phase='idle';runningCode='';active=null;stamps.clear();lastTime=-Infinity;}
  return {read,reset};
}

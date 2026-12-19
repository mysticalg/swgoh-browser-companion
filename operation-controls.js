// Restart is queued in this page only. Settings are read after the old run settles.
let pending=null;
export function restartDecision(pending,operation,busy){
 if(!pending)return 'none';
 if(!operation||operation.id!==pending.id)return 'discard';
 if(busy)return 'wait';
 if(operation.uncertain||!['stopped','finished'].includes(operation.status))return 'discard';
 return 'restart';
}
export function renderOperationControls(data,request){
 const operation=data.operation;
 const groups=[['smartrun','smart.run','Smart complete'],['completeallquests','quests.complete','Complete quests'],['questscomplete','quests.complete','Complete quests']];
 for(const [id,action,label] of groups){
  const start=document.getElementById(id);if(!start)continue;
  let box=document.getElementById(id+'-controls');
  if(!box){box=document.createElement('div');box.id=id+'-controls';const cancel=document.createElement('button'),restart=document.createElement('button'),status=document.createElement('p');cancel.textContent='Cancel '+label;cancel.dataset.cancel='';restart.textContent='Restart '+label;restart.dataset.restart='';status.setAttribute('role','status');box.append(cancel,restart,status);start.after(box);}
  const active=data.busy&&operation?.action===action&&['running','cancelling'].includes(operation.status);
  const cancel=box.querySelector('[data-cancel]'),restart=box.querySelector('[data-restart]');
  cancel.disabled=!active;restart.disabled=!active||!!pending||operation?.uncertain;
  cancel.onclick=()=>{pending=null;request('/api/operation/cancel',{id:operation.id});};
  restart.onclick=()=>{pending={id:operation.id,button:id};request('/api/operation/cancel',{id:operation.id});};
  box.querySelector('p').textContent=operation?.action===action?(pending?.id===operation.id?'Restart queued. Change settings now; waiting for the current request to settle.':operation.status==='cancelling'?'Cancelling after the current request settles…':operation.status==='stopped'?operation.uncertain?'Stopped: uncertain request. Review account before starting again.':'Stopped. Completed actions remain completed. Change settings and start again.':operation.status==='running'?'Running. Cancel stops subsequent actions; completed actions are not undone.':''):'';
 }
 const decision=restartDecision(pending,operation,data.busy);
 if(decision==='discard')pending=null;
 if(decision==='restart'){
  const button=document.getElementById(pending.button);pending=null;
  // Existing click handlers collect the latest values, including all spending limits.
  if(button&&!button.disabled){button.onclick();}
 }
}

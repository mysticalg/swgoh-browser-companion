/** Internal trusted root adapter contract, not an account/network API. */
export interface OwnedUnit {accountId:string;definition:string;instanceId:string;modelKey:string|null;stars:number}
export interface ArrivalEvidence {
 schema:'cantina-arrival-evidence/v1';eventKey:string;accountId:string;sourceGeneration:string;presentationSessionId:string;
 scopeKey:'account-owned-roster/full/v1';observedAt:number;unit:OwnedUnit;
 proof: {kind:'authoritative-activation';sourceEventId:string;confirmedRevision:string} |
 {kind:'consecutive-complete-owned-addition';beforeRevision:string;afterRevision:string;beforeSequence:number;afterSequence:number};
}
export interface Context {
 accountIds:string[];sourceGeneration:string;presentationSessionId:string;scopeKey:'account-owned-roster/full/v1';
 roomKey:string;geometryEvidenceKey:string;privateAllowed:boolean;visible:boolean;reducedMotion:boolean;
}
export interface Capability {
 available:boolean;reason?:string;definition:string;modelKey:string;modelSha256:string;avatarSha256:string;evidenceKey:string;
 originalRigVerified:true;idleVerified:true;moveVerified:boolean;moveKind?:'walk'|'run';
}
export interface Placement {verifiedSafe:true;[key:string]:unknown}
export interface Reservation {
 fullSweepReserved:true;geometryEvidenceKey:string;entry:Placement;destination:Placement;
 route:{reachable:true;authorship:'app-room-geometry';[key:string]:unknown};
 valid():boolean;releaseAll(reason?:string):void;
}
export interface MotionSession {
 exclusive:true;evidenceKey:string;
 startAt(input:{placement:Placement;mode:'walk'|'run'|'idle';reservation:Reservation}):void;
 advance(dt:number,reservation:Reservation):{safe:boolean;phase:'moving'|'arrived'|'blocked'};
 settle(dt:number,reservation:Reservation):{safe:boolean;phase:'settling'|'idle'|'blocked'};
 pause(hidden:boolean):void;restore(reason?:string):void;release():void;
}
export interface Actor {
 identity:OwnedUnit & {modelSha256:string;avatarSha256:string};
 acquireMotion(input:{owner:symbol;capability:Capability;signal:AbortSignal}):MotionSession;
 disposeOwned(reason?:string):void;
}
export interface ParentScene {
 hasResident(event:ArrivalEvidence):boolean;
 resolveCapability(event:ArrivalEvidence,input:{signal:AbortSignal;context:Context}):Promise<Capability|null>;
 reserveArrival(input:{event:ArrivalEvidence;capability:Capability;context:Context;mode:'arrival'|'static-idle';signal:AbortSignal}):Promise<Reservation|null>;
 loadActor(input:{event:ArrivalEvidence;capability:Capability;context:Context;signal:AbortSignal}):Promise<Actor>;
 /** Synchronous, atomic ownership transfer; then root ticks idle exactly once. */
 adoptResident(input:{event:ArrivalEvidence;context:Context;actor:Actor;session:MotionSession;lease:Reservation;signal:AbortSignal;isCurrent():boolean}):{release(reason?:string):void};
}
export interface ArrivalController {
 readonly token:number;setContext(context:Context):number;
 enqueue(event:ArrivalEvidence,input:{token:number}):{accepted:boolean;reason?:string};
 pump():Promise<void>;update(dt:number):void;retry(eventKey:string):boolean;cancel(eventKey:string,reason?:string):boolean;
 cancelAll(reason?:string):void;dispose():void;
 state():{token:number;pending:{eventKey:string;accountId:string;state:string;reason?:string}[];active:number;residents:number};
}
export function createActivationArrivals(input:{scene:ParentScene;onStatus?:(status:unknown)=>void;maxActive?:number;maxPending?:number;maxDelta?:number;maxTravelSeconds?:number}):ArrivalController;
export interface Snapshot {
 schema:'confirmed-account-roster/v1';confirmed:true;accountId:string;sourceGeneration:string;presentationSessionId:string;
 scopeKey:string;revision:string;sequence:number;observedAt:number;complete:boolean;cached:boolean;restored:boolean;partial:boolean;expectedCount:number;
 units:{accountId:string;definition:string;instanceId:string;stars:number;locked:boolean;source:'confirmed-inventory-unit'}[];
 activationReceipts?:{producer:'authoritative-unit-activation';confirmed:true;sourceEventId:string;accountId:string;definition:string;instanceId:string;confirmedRevision:string;sourceGeneration:string;presentationSessionId:string;observedAt:number}[];
}
export interface EvidenceState {version:1;known:Record<string,string>;receipts:string[];revisions:string[];context:unknown;cursor:unknown;lastSequence:number;lastObservedAt:number}
export interface EvidenceResult {state:EvidenceState;events:ArrivalEvidence[];reason:string}
export type DefinitionResolver=(definition:string)=>{definition:string;type:1|2;modelKey:string|null;initialStars?:number}|null;
export function emptyArrivalEvidence():EvidenceState;
export function reduceArrivalEvidence(state:EvidenceState|null|undefined,sample:Snapshot,input:{definitionFor:DefinitionResolver}):EvidenceResult;
export function createArrivalObserver(input:{ledger:{transact(accountId:string,reduce:(previous:EvidenceState|undefined)=>EvidenceResult):Promise<EvidenceResult>};definitionFor:DefinitionResolver;notify?:(events:ArrivalEvidence[])=>void|Promise<void>}):{observe(sample:Snapshot):Promise<EvidenceResult>};

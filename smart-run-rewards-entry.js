import {mountSmartRunRewards} from './smart-run-rewards.js';
import {loadSmartRunRewardsPackage} from './smart-run-rewards-package.js';
import {nativeEffectsContext,nativeEffectsEnabled,nativeEffectsVolume,unlockNativeEffects} from './ui-sfx.js';
import './smart-run-rewards.css';

export function mountCompanionSmartRunRewards({icon,reportError}={}){
 let storage;try{storage=localStorage;}catch{}
 return mountSmartRunRewards({storage,icon,reportError,loadAssets:()=>loadSmartRunRewardsPackage(),
  getContext:nativeEffectsContext,enabled:nativeEffectsEnabled,effectsVolume:nativeEffectsVolume,unlock:unlockNativeEffects});
}

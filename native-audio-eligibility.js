import {companionEndpoint} from './companion-endpoint.js';
/** Retain original loopback audio hosts; explicitly designated same-origin HTTPS
 * companion metadata admits the private migrated app. Public support alone does
 * not authorize original local/native media. No endpoint requests are made. */
export function nativeAudioEligible({location=globalThis.location,document=globalThis.document}={}){
 return ['127.0.0.1','localhost','[::1]'].includes(location?.hostname)
  || companionEndpoint({location,document}).privateServer;
}

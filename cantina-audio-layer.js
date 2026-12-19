export function createAudioLayer({media,enabled=()=>true,visible=()=>true,volume=.25}){
 let chosen=false,wanted=false,ducked=false;media.loop=true;media.volume=volume;
 const applyVolume=()=>{media.volume=ducked?0:volume;};
 const sync=()=>{if(chosen&&wanted&&enabled()&&visible())return Promise.resolve(media.play()).catch(()=>false);media.pause();return Promise.resolve(false);};
 return {select(url){media.pause();media.src=url;chosen=true;wanted=true;return sync();},sync,toggle(){wanted=!wanted;return sync();},setLoop(value){media.loop=Boolean(value);},setVolume(value){volume=Math.max(0,Math.min(1,Number(value)||0));applyVolume();},setDucked(value){ducked=Boolean(value);applyVolume();},destroy(){wanted=false;media.pause();media.removeAttribute('src');media.load();},get playing(){return wanted;}};
}

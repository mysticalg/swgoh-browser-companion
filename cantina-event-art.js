import catalogue from './assets/cantina-event-art/catalogue.json';
const files=import.meta.glob('./assets/cantina-event-art/*.webp',{eager:true,query:'?url',import:'default'});

/** Exact native GameEvent.image texture; no title-based image substitutions. */
export function cantinaEventArt(texture){
 const file=catalogue.textures[texture]?.file,src=file&&files[`./assets/cantina-event-art/${file}`];
 if(!src)return null;
 const image=document.createElement('img');image.src=src;image.alt='';image.loading='lazy';return image;
}

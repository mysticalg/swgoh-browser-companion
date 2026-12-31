import catalogue from './assets/cantina-event-art/catalogue.json';
const files=import.meta.glob('./assets/cantina-event-art/*.webp',{eager:true,query:'?url',import:'default'});
const sprites={
 complete:new URL('./assets/quest-toast-native/sprites/checkmark_complete.png',import.meta.url).href,
 star:new URL('./assets/roster-frames/rarity_star.webp',import.meta.url).href,
 emptyStar:new URL('./assets/roster-frames/rarity_star_empty.webp',import.meta.url).href,
};

export function cantinaEventArtMetadata(texture){
 const row=catalogue.textures[texture];
 return row&&row.width>0&&row.height>0?{...row,kind:row.height>row.width*1.2?'portrait':'square'}:null;
}

/** Native atlas crops already recorded by the quest-toast and roster manifests. */
export function cantinaEventSprite(kind){
 const src=sprites[kind];if(!src)return null;
 const image=document.createElement('img');image.src=src;image.alt='';image.className='ce-native-sprite';image.width=kind==='complete'?52:16;image.height=image.width;image.draggable=false;return image;
}

/** Exact native GameEvent.image texture; no title-based image substitutions. */
export function cantinaEventArt(texture){
 const row=cantinaEventArtMetadata(texture),file=row?.file,src=file&&files[`./assets/cantina-event-art/${file}`];
 if(!src)return null;
 // Reserve the exact intrinsic ratio before decoding. Modal rerenders and
 // scroll restoration must not leave lazy images with a blank placeholder.
 const image=document.createElement('img');image.src=src;image.alt='';image.loading='eager';image.decoding='async';image.width=row.width;image.height=row.height;image.draggable=false;image.dataset.nativeTexture=texture;image.dataset.artKind=row.kind;return image;
}

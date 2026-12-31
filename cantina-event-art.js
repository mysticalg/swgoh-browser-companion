import catalogue from './assets/cantina-event-art/catalogue.json';
const files=import.meta.glob('./assets/cantina-event-art/*.webp',{eager:true,query:'?url',import:'default'});
const sprites={
 complete:new URL('./assets/quest-toast-native/sprites/checkmark_complete.png',import.meta.url).href,
 star:new URL('./assets/roster-frames/rarity_star.webp',import.meta.url).href,
 emptyStar:new URL('./assets/roster-frames/rarity_star_empty.webp',import.meta.url).href,
};

export function cantinaEventArtMetadata(texture){
 const row=catalogue.textures[texture];
 const frame=catalogue.frames?.[row?.displayFrame];
 return row&&row.width>0&&row.height>0&&frame?.width>0&&frame?.height>0
  ?{...row,frame,kind:'portrait',textureKind:row.height>row.width*1.2?'portrait':'square'}:null;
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
 // The native EventListItem maps the FULL texture UV onto a 360x504 quad.
 // Raster dimensions describe packing, not the intended character geometry.
 const image=document.createElement('img');image.src=src;image.alt='';image.loading='eager';image.decoding='async';image.width=row.frame.width;image.height=row.frame.height;image.draggable=false;
 image.style.setProperty('--ce-art-aspect',String(row.frame.width/row.frame.height));
 image.dataset.nativeTexture=texture;image.dataset.artKind=row.kind;image.dataset.nativeFrame=row.displayFrame;
 image.dataset.textureWidth=String(row.width);image.dataset.textureHeight=String(row.height);return image;
}

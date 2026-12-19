const LIKES_KEY="hitel:likes:v2";
const ACTIONS_KEY="hitel:actions:v1";
const REGION_KEY="hitel:region";
const read=(key,fallback=[])=>{try{const value=JSON.parse(localStorage.getItem(key)||"null");return value??fallback;}catch{return fallback;}};
const write=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));return true;}catch{return false;}};

export const readLikes=()=>{const value=read(LIKES_KEY);return Array.isArray(value)?value.filter(x=>x&&typeof x.path==="string"):[];};
export const isLiked=path=>readLikes().some(x=>x.path===path);
export function toggleLike(item){
  const current=readLikes(),exists=current.some(x=>x.path===item.path);
  const next=exists?current.filter(x=>x.path!==item.path):[{id:item.id||item.path,path:item.path,title:item.title||item.path,categoryId:item.categoryId||"",savedAt:new Date().toISOString()},...current];
  write(LIKES_KEY,next.slice(0,100));return !exists;
}
export const readActions=()=>{const value=read(ACTIONS_KEY);return Array.isArray(value)?value.filter(x=>x&&x.id):[];};
export function saveActionDraft({categoryId,categoryName,action,title,path,date="",note=""}){
  const item={id:globalThis.crypto?.randomUUID?.()||String(Date.now()),categoryId,categoryName,action,title,path,date,note:note.slice(0,300),status:"draft",createdAt:new Date().toISOString()};
  write(ACTIONS_KEY,[item,...readActions()].slice(0,100));return item;
}
export function removeAction(id){write(ACTIONS_KEY,readActions().filter(x=>x.id!==id));}
export const readRegion=()=>{try{return localStorage.getItem(REGION_KEY)||"전체 지역";}catch{return "전체 지역";}};
export function saveRegion(region){try{localStorage.setItem(REGION_KEY,region);}catch{/* Session only */}}

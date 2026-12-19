const LIKES_KEY="hitel:likes:v2";
const ACTIONS_KEY="hitel:actions:v1";
const REGION_KEY="hitel:region";
const RECENT_KEY="hitel:recent:v1";
const COMPARE_KEY="hitel:comparisons:v1";
const AI_SETTINGS_KEY="hitel:ai-settings:v1";
const API_KEY="hitel-photo-dev-api-key-v1";
const read=(key,fallback=[])=>{try{const value=JSON.parse(localStorage.getItem(key)||"null");return value??fallback;}catch{return fallback;}};
const write=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));return true;}catch{return false;}};
const changed=()=>window.dispatchEvent(new Event("hitel:activitychange"));

export const readLikes=()=>{const value=read(LIKES_KEY);return Array.isArray(value)?value.filter(x=>x&&typeof x.path==="string"):[];};
export const isLiked=path=>readLikes().some(x=>x.path===path);
export function toggleLike(item){
  const current=readLikes(),exists=current.some(x=>x.path===item.path);
  const next=exists?current.filter(x=>x.path!==item.path):[{id:item.id||item.path,path:item.path,title:(item.demo?"[예시] ":"")+(item.title||item.path),categoryId:item.categoryId||"",savedAt:new Date().toISOString()},...current];
  write(LIKES_KEY,next.slice(0,100));changed();return !exists;
}
export const readActions=()=>{const value=read(ACTIONS_KEY);return Array.isArray(value)?value.filter(x=>x&&x.id):[];};
export function saveActionDraft({categoryId,categoryName,action,title,path,date="",note=""}){
  const item={id:globalThis.crypto?.randomUUID?.()||String(Date.now()),categoryId,categoryName,action,title,path,date,note:note.slice(0,300),status:"draft",createdAt:new Date().toISOString()};
  write(ACTIONS_KEY,[item,...readActions()].slice(0,100));changed();return item;
}
export function removeAction(id){write(ACTIONS_KEY,readActions().filter(x=>x.id!==id));changed();}
export const readRegion=()=>{try{return localStorage.getItem(REGION_KEY)||"전체 지역";}catch{return "전체 지역";}};
export function saveRegion(region){try{localStorage.setItem(REGION_KEY,region);}catch{/* Session only */}}

export function readRecent(){const value=read(RECENT_KEY);return Array.isArray(value)?value.filter(x=>x&&x.path&&x.title):[];}
export function trackRecent(item){
  if(!item?.path||!item?.title)return;
  const next=[{path:item.path,title:(item.demo?"[예시] ":"")+item.title,categoryId:item.categoryId||"medical",kind:item.kind||"service",viewedAt:Date.now()},...readRecent().filter(x=>x.path!==item.path)];
  write(RECENT_KEY,next.slice(0,40));changed();
}
export function clearRecent(){write(RECENT_KEY,[]);changed();}
export function readComparisons(){const value=read(COMPARE_KEY);return Array.isArray(value)?value.filter(x=>x&&x.id&&x.path):[];}
export function saveComparison(config,items){
  if(!config||!items?.length)return;
  const ids=items.map(x=>x.id),id=config.id+":"+ids.slice().sort().join(",");
  const item={id,categoryId:config.id,itemIds:ids,itemTitles:items.map(x=>(x.demo?"[예시] ":"")+x.title),path:`/category/${config.id}/compare?items=${ids.join(",")}`,updatedAt:Date.now()};
  write(COMPARE_KEY,[item,...readComparisons().filter(x=>x.id!==id)].slice(0,30));changed();
}
export function readAiPreferences(){const value=read(AI_SETTINGS_KEY,{});return{autoRead:!!value.autoRead,voiceInput:value.voiceInput!==false};}
export function saveAiPreferences(value){write(AI_SETTINGS_KEY,{autoRead:!!value.autoRead,voiceInput:value.voiceInput!==false});window.dispatchEvent(new Event("hitel:settingschange"));}
export function readApiKey(){try{return localStorage.getItem(API_KEY)||"";}catch{return"";}}
export function saveApiKey(value){try{localStorage.setItem(API_KEY,value);}catch{}window.dispatchEvent(new Event("hitel:settingschange"));}
export function clearApiKey(){try{localStorage.removeItem(API_KEY);}catch{}window.dispatchEvent(new Event("hitel:settingschange"));}


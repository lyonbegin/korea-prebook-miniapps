import {readActions,removeAction} from "./platformStore";

export const HISTORY_KEY="hitel-ai-consultations-v1";
const LEGACY_KEY="hitel:actions:v1";
const LIKES_KEY="hitel:likes:v2";
const RECENT_KEY="hitel:recent:v1";
const COMPARE_KEY="hitel:comparisons:v1";
export const STATUS_LABELS={
  consulting:"상담 진행 중",
  draft:"예약 요청 초안 · 미전송",
  modification_draft:"변경 요청 초안 · 미전송",
  submitted:"제공처 확인 중",
  confirmed:"예약 확정",
  completed:"이용 완료",
  cancelled:"취소됨",
  failed:"진행 중단",
  cancellation_draft:"취소 요청 초안 · 미전송"
};
const uid=()=>globalThis.crypto?.randomUUID?.()||String(Date.now()+Math.random());
const time=value=>typeof value==="number"?value:Date.parse(value)||Date.now();
const read=(key,fallback=[])=>{try{const value=JSON.parse(localStorage.getItem(key)||"null");return Array.isArray(value)?value:fallback;}catch{return fallback;}};
const write=(key,value)=>{try{localStorage.setItem(key,JSON.stringify(value));return true;}catch{return false;}};
const event=(type,label)=>({id:uid(),type,label,at:Date.now()});
export const statusLabel=status=>STATUS_LABELS[status]||STATUS_LABELS.consulting;

function normalize(record){
  const updatedAt=time(record.updatedAt||record.createdAt);
  return {
    ...record,
    id:record.id||uid(),
    title:record.title||record.context?.service||"자유 상담",
    contextKey:record.contextKey||record.context?.source||record.context?.category||"general",
    context:record.context||{},
    messages:Array.isArray(record.messages)?record.messages.filter(x=>x&&x.text).map(({id,role,text})=>({id:id||uid(),role,text})) : [],
    status:record.status||"consulting",
    booking:{date:"",time:"협의",note:"",...(record.booking||{})},
    timeline:Array.isArray(record.timeline)&&record.timeline.length?record.timeline:[event("created","상담 기록 생성")],
    createdAt:time(record.createdAt||updatedAt),
    updatedAt
  };
}
export function readConsultations(){return read(HISTORY_KEY).filter(x=>x&&x.id).map(normalize);}
function legacyRecords(){
  return readActions().filter(action=>!readConsultations().some(x=>x.id===action.id)).map(action=>{
    const date=String(action.date||"").match(/\d{4}-\d{2}-\d{2}/)?.[0]||"";
    const timePart=date?String(action.date).replace(date,"").trim():String(action.date||"");
    return normalize({
      id:action.id,legacy:true,title:action.title,status:"draft",
      contextKey:action.path||action.categoryId||"general",
      context:{category:action.categoryId||"",service:action.title||"",source:action.path||""},
      messages:[{id:"legacy-"+action.id,role:"assistant",text:"이전에 저장한 예약 요청 초안입니다. 제공처에 전송되지 않았습니다. 리버와 수정하거나 예약 상담을 이어갈 수 있습니다."}],
      booking:{date,time:timePart||"협의",note:action.note||""},
      createdAt:action.createdAt,updatedAt:action.createdAt,
      timeline:[{id:"legacy-event-"+action.id,type:"draft",label:"기존 예약 요청 초안 · 미전송",at:time(action.createdAt)}]
    });
  });
}
export function readActivities(){return [...readConsultations(),...legacyRecords()].sort((a,b)=>b.updatedAt-a.updatedAt);}
export function getActivity(id){return id?readActivities().find(x=>x.id===id)||null:null;}
export function saveActivity(value){
  const record=normalize({...value,updatedAt:Date.now()});
  write(HISTORY_KEY,[record,...readConsultations().filter(x=>x.id!==record.id)].sort((a,b)=>b.updatedAt-a.updatedAt).slice(0,60));
  if(record.legacy||readActions().some(x=>x.id===record.id))removeAction(record.id);
  window.dispatchEvent(new Event("hitel:activitychange"));
  return record;
}
export function patchActivity(id,patch={},timelineEvent=null){
  const current=getActivity(id);if(!current)return null;
  const next={...current,...patch,booking:{...current.booking,...(patch.booking||{})},timeline:timelineEvent?[...current.timeline,timelineEvent]:current.timeline};
  return saveActivity(next);
}
export function deleteActivity(id){
  write(HISTORY_KEY,readConsultations().filter(x=>x.id!==id));
  removeAction(id);
  window.dispatchEvent(new Event("hitel:activitychange"));
}
export function cloneActivity(id,mode="reconsult"){
  const source=getActivity(id);if(!source)return null;
  const rebook=mode==="rebook",now=Date.now(),newId=uid();
  return saveActivity({
    id:newId,title:source.title,context:source.context,contextKey:source.contextKey,
    status:"consulting",booking:{date:"",time:"협의",note:""},
    messages:[{id:uid(),role:"assistant",text:rebook?`지난 ${source.title} 상담 조건을 바탕으로 새 예약 상담을 시작합니다. 날짜와 시간은 새로 확인해 주세요.`:`지난 ${source.title} 상담 내용을 참고해 새 상담을 시작합니다. 추가로 궁금한 점을 말씀해 주세요.`}],
    clonedFrom:source.id,createdAt:now,updatedAt:now,
    timeline:[event("created",rebook?"이전 기록에서 재예약 상담 시작":"이전 기록에서 재상담 시작")]
  });
}
export function clearActivityData(){
  for(const key of [HISTORY_KEY,LEGACY_KEY,LIKES_KEY,RECENT_KEY,COMPARE_KEY]){try{localStorage.removeItem(key);}catch{}}
  window.dispatchEvent(new Event("hitel:activitychange"));
}
export function makeTimelineEvent(type,label){return event(type,label);}
export function lastMessage(record){return [...(record?.messages||[])].reverse().find(x=>x.role==="assistant")?.text||"아직 저장된 상담 답변이 없습니다.";}

import React,{useEffect,useRef,useState} from "react";
import {ArrowUp,Camera,Clock,ImagePlus,Mic,Plus,Square,Volume2,X} from "lucide-react";
import {aiRoute,categoryImage,readAiContext} from "../lib/platformContext";
import {getCategory} from "../lib/categoryConfig";
import {getActivity,makeTimelineEvent,readActivities,saveActivity,statusLabel} from "../lib/activityStore";
import {readAiPreferences,readApiKey} from "../lib/platformStore";
import {RiverAvatar} from "./RiverConcierge";

const EFFORT_KEY="hitel-tutor-reasoning-effort-v1",MODEL="gpt-6-luna";
const uid=()=>globalThis.crypto?.randomUUID?.()||String(Date.now()+Math.random());
const readEffort=()=>{try{return localStorage.getItem(EFFORT_KEY)||"low";}catch{return"low";}};
const initialMessages=context=>[{id:"welcome",role:"assistant",text:context.service?`${context.service}에 대해 궁금한 점을 말씀해 주세요. 선택한 정보를 바탕으로 상담은 물론 예약·변경·취소 상담까지 이어서 도와드릴게요.`:"어떤 서비스를 찾고 계신가요? 원하는 조건을 편하게 말씀해 주세요. 상담부터 예약·변경·취소 상담까지 이 대화에서 도와드릴게요."}];
const defaultMeta=()=>({status:"consulting",booking:{date:"",time:"협의",note:""},timeline:[],createdAt:Date.now(),lastAction:"",originalStatus:"",originalBooking:null});
const localToday=()=>{const now=new Date();return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,"0")}-${String(now.getDate()).padStart(2,"0")}`;};
function intentText(record,intent){
  const title=record?.title||"선택한 서비스";
  return ({
    plan:`${title}의 예약·일정을 이 대화에서 확인하겠습니다. 아래 카드에 희망 일정을 입력하거나 원하는 조건을 말씀해 주세요.`,
    modify:`저장된 ${title} 예약 요청 정보를 수정합니다. 기존 내용은 유지되어 있으니 바뀔 날짜·시간·옵션을 확인해 주세요.`,
    cancel:`${title}의 취소 상담을 시작합니다. 제공처가 실제 연동되지 않은 경우 취소가 접수된 것이 아니라 취소 요청 초안으로만 저장됩니다.`,
    status:`현재 상태는 ‘${statusLabel(record?.status)}’입니다. 마지막 진행 기록과 다음 행동을 확인한 뒤 이어서 도와드릴게요.`,
    retry:`중단된 ${title} 진행을 재시도합니다. 기존 입력 정보를 유지했으니 희망 일정과 남은 조건부터 다시 확인해 주세요.`
  })[intent]||"";
}
function systemPrompt(context,meta,intent){return `당신은 HITEL의 생활 서비스 AI ‘리버’입니다. 사용자의 언어로 간결하고 친절하게 답하세요. 가상 예시가 표시된 서비스는 체험용입니다. 실제 제공처나 확정 가능한 조건으로 안내하거나 외부로 요청하지 마세요. 현재 선택 정보: 카테고리 ${context.category||"없음"}, 서비스 ${context.service||"없음"}, 업체 ${context.provider||"미정"}, 담당자 ${context.expert||"미정"}, 옵션 ${context.option||"미정"}, 표시 가격 ${context.price||"정보 없음"}, 현재 상태 ${statusLabel(meta.status)}, 희망일 ${meta.booking?.date||"미정"}, 희망시간 ${meta.booking?.time||"미정"}. 요청 작업: ${intent||"일반 상담"}. 상담과 예약·일정 변경·취소·재예약·재상담은 모두 별도 페이지로 보내지 말고 이 대화에서 진행하세요. 카테고리와 업체에 따라 필요한 예약 조건이 다르므로 빠진 조건을 확인하세요. 저장된 정보와 사용자가 제공한 사진·설명을 구분하고, 실제 가격·재고·진료·법률 판단·예약 가능 시간·접수·확정·취소 완료를 지어내지 마세요. 외부 제공처 연동 결과가 없으면 예약 또는 취소 요청 초안이라고 정확히 말하세요. 예약·변경·취소를 실제 실행하기 전에는 사용자의 명시적인 최종 확인이 필요합니다. 의료·법률·세무 등은 일반 정보와 전문가 확인이 필요한 부분을 구분하세요.`;}
async function preparePhoto(file){if(!file.type.startsWith("image/"))throw Error("이미지 파일만 첨부할 수 있습니다.");const src=URL.createObjectURL(file);try{const image=new Image();image.src=src;await image.decode();const canvas=document.createElement("canvas"),ratio=Math.min(1,1600/Math.max(image.naturalWidth,image.naturalHeight));canvas.width=Math.max(1,Math.round(image.naturalWidth*ratio));canvas.height=Math.max(1,Math.round(image.naturalHeight*ratio));const ctx=canvas.getContext("2d");ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);let quality=.84,url=canvas.toDataURL("image/jpeg",quality);while(url.length>460000&&quality>.45){quality-=.1;url=canvas.toDataURL("image/jpeg",quality);}if(url.length>460000)throw Error("사진 크기가 너무 큽니다.");return{name:file.name||"상담 사진",url};}finally{URL.revokeObjectURL(src);}}

export default function AiConsultation({route,go}){
 const routeContext=readAiContext(route),{recordId,intent,fresh,...context}=routeContext,config=context.category?getCategory(context.category):null;
 const contextKey=context.source||context.category||"general";
 const[messages,setMessages]=useState(()=>initialMessages(context)),[text,setText]=useState(""),[photos,setPhotos]=useState([]),[running,setRunning]=useState(false),[error,setError]=useState(""),[apiKey,setApiKey]=useState(readApiKey),[effort,setEffort]=useState(readEffort),[preferences,setPreferences]=useState(readAiPreferences),[history,setHistory]=useState(readActivities),[historyOpen,setHistoryOpen]=useState(false),[threadId,setThreadId]=useState(uid),[meta,setMeta]=useState(defaultMeta),[bookingDraft,setBookingDraft]=useState({date:"",time:"협의",note:""}),[planner,setPlanner]=useState(false),[cancelPanel,setCancelPanel]=useState(false);
 const abort=useRef(null),file=useRef(null),camera=useRef(null),recognition=useRef(null),scroll=useRef(null);
 useEffect(()=>{
  const saved=fresh?null:recordId?getActivity(recordId):readActivities().filter(x=>x.contextKey===contextKey).sort((a,b)=>b.updatedAt-a.updatedAt)[0];
  const nextMeta=saved?{status:saved.status,booking:saved.booking,timeline:saved.timeline,createdAt:saved.createdAt,lastAction:saved.lastAction||"",originalStatus:saved.originalStatus||"",originalBooking:saved.originalBooking||null}:defaultMeta();
  let nextMessages=saved?.messages?.length?saved.messages:initialMessages(context);
  const actionMessage=intentText(saved,intent);if(actionMessage)nextMessages=[...nextMessages,{id:"intent-"+uid(),role:"assistant",text:actionMessage}];
  setThreadId(saved?.id||uid());setMeta(nextMeta);setBookingDraft({date:saved?.booking?.date||"",time:saved?.booking?.time||"협의",note:saved?.booking?.note||""});setMessages(nextMessages);setPlanner(["plan","modify","retry"].includes(intent));setCancelPanel(intent==="cancel");setText("");setPhotos([]);setError("");setHistoryOpen(false);setHistory(readActivities());
 },[route]);
 useEffect(()=>{const update=()=>{setApiKey(readApiKey());setPreferences(readAiPreferences());setEffort(readEffort());};window.addEventListener("hitel:settingschange",update);return()=>window.removeEventListener("hitel:settingschange",update);},[]);
 useEffect(()=>{scroll.current?.scrollTo({top:scroll.current.scrollHeight,behavior:"smooth"});},[messages,running,planner,cancelPanel]);
 useEffect(()=>{
  if(messages.length===1&&messages[0].id==="welcome"&&!meta.timeline.length)return;
  saveActivity({id:threadId,contextKey,title:context.service||"자유 상담",context,messages:messages.filter(x=>x.text).slice(-60),...meta,updatedAt:Date.now()});setHistory(readActivities());
 },[messages,meta,threadId,contextKey]);
 useEffect(()=>()=>{abort.current?.abort();recognition.current?.abort();window.speechSynthesis?.cancel();},[]);
 function speak(value){if(!value||!window.speechSynthesis)return;window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(value);utterance.lang="ko-KR";window.speechSynthesis.speak(utterance);}
 function readAloud(){const latest=[...messages].reverse().find(x=>x.role==="assistant"&&x.id!=="welcome");if(latest)speak(latest.text);}
 async function choose(event){const files=Array.from(event.target.files||[]);event.target.value="";if(!files.length)return;setError("");try{const ready=[];for(const item of files.slice(0,3-photos.length))ready.push(await preparePhoto(item));setPhotos(current=>[...current,...ready].slice(0,3));if(files.length+photos.length>3)setError("사진은 한 번에 3장까지 첨부할 수 있습니다.");}catch(e){setError(String(e.message||e));}}
 function speech(){const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;if(!Recognition){setError("이 브라우저에서는 음성 인식을 사용할 수 없습니다.");return;}if(recognition.current){recognition.current.stop();recognition.current=null;return;}const instance=new Recognition(),original=text;recognition.current=instance;instance.lang="ko-KR";instance.interimResults=true;instance.onresult=event=>setText(original+Array.from(event.results,result=>result[0].transcript).join(""));instance.onerror=()=>{setError("음성 입력을 다시 시도해 주세요.");recognition.current=null;};instance.onend=()=>{recognition.current=null;};instance.start();}
 function persistPlan(event){
  event.preventDefault();if(!bookingDraft.date){setError("희망 날짜를 선택해 주세요. 실제 가능 일정은 제공처가 확인해야 합니다.");return;}if(bookingDraft.date<localToday()){setError("지나간 날짜는 선택할 수 없습니다. 오늘 이후의 희망 날짜를 선택해 주세요.");return;}
  const retrying=intent==="retry",external=["submitted","confirmed"].includes(meta.status)||["submitted","confirmed"].includes(meta.originalStatus),modifying=intent==="modify"||meta.status!=="consulting";
  const nextStatus=external?"modification_draft":"draft",action=retrying?"retry":modifying?"modify":"plan";
  const label=external?"예약 변경 요청 초안 저장 · 미전송":retrying?"중단된 예약 요청 재시도 · 미전송":modifying?"예약 요청 초안 수정 · 미전송":"예약 요청 초안 저장 · 미전송";
  setMeta(current=>({...current,status:nextStatus,booking:bookingDraft,lastAction:action,originalStatus:external?(current.originalStatus||current.status):"",originalBooking:external?(current.originalBooking||current.booking):null,timeline:[...current.timeline,makeTimelineEvent(external?"modification_draft":retrying?"retry":modifying?"modified":"draft",label)]}));
  const summary=`${bookingDraft.date} · ${bookingDraft.time||"협의"}${bookingDraft.note?"\n요청 메모: "+bookingDraft.note:""}`;
  const result=external?"변경 내용을 예약 변경 요청 초안으로 저장했어요. 제공처의 기존 접수·확정 상태는 그대로이며, 아직 변경을 전송하지 않았습니다.":retrying?"중단된 예약 요청을 이 기기에서 다시 시작했어요. 아직 제공처에 전송되지 않았습니다.":`${modifying?"변경한":"입력한"} 내용을 예약 요청 초안으로 이 기기에 저장했어요. 아직 제공처에 전송되거나 예약이 접수·확정된 상태는 아닙니다.`;
  setMessages(current=>[...current,{id:uid(),role:"user",text:modifying?"예약 요청 정보를 수정할게요.\n"+summary:"예약·일정 상담을 진행할게요.\n"+summary},{id:uid(),role:"assistant",text:result+" 이 대화에서 조건을 더 확인하거나 MY에서 다시 관리할 수 있습니다."}]);
  setPlanner(false);setError("");
 }
 function persistCancellation(){
  setMeta(current=>({...current,status:"cancellation_draft",lastAction:"cancel",originalStatus:current.originalStatus||current.status,originalBooking:current.originalBooking||current.booking,timeline:[...current.timeline,makeTimelineEvent("cancellation_draft","취소 요청 초안 저장 · 미전송")]}));
  setMessages(current=>[...current,{id:uid(),role:"user",text:"예약 취소를 요청하고 싶어요."},{id:uid(),role:"assistant",text:"취소 요청 초안을 저장했어요. 현재 제공처 취소 연동이 없어 실제 취소가 접수·완료된 것은 아닙니다. 제공처 연결 후 이 대화의 정보를 바탕으로 취소를 진행할 수 있습니다."}]);setCancelPanel(false);setError("");
 }
 async function send(event){
  event?.preventDefault();if(running||(!text.trim()&&!photos.length))return;
  if(!apiKey){window.dispatchEvent(new Event("hitel:opensettings"));setError("리버와 대화하려면 햄버거 메뉴의 AI 연결 설정을 확인해 주세요.");return;}
  const prompt=text.trim()||"첨부한 사진을 바탕으로 상담해 주세요.",user={id:uid(),role:"user",text:prompt,photos},assistantId=uid(),outgoing=[...messages.filter(x=>x.id!=="welcome"),user];
  setMessages([...outgoing,{id:assistantId,role:"assistant",text:""}]);setText("");setPhotos([]);setError("");setRunning(true);const controller=new AbortController();abort.current=controller;
  try{
   const apiMessages=outgoing.slice(-20).map(message=>({role:message.role,content:message.photos?.length?[{type:"text",text:message.text},...message.photos.map(photo=>({type:"image_url",image_url:{url:photo.url,detail:"high"}}))]:message.text}));
   const response=await fetch("https://api.openai.com/v1/chat/completions",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+apiKey,Accept:"text/event-stream"},body:JSON.stringify({model:MODEL,messages:[{role:"system",content:systemPrompt(context,meta,intent)},...apiMessages],stream:true,reasoning_effort:effort,max_completion_tokens:4000}),credentials:"omit",signal:controller.signal});
   if(!response.ok)throw Error("AI 연결 응답 오류 ("+response.status+")");if(!response.body)throw Error("AI 응답 스트림이 없습니다.");
   const reader=response.body.getReader(),decoder=new TextDecoder();let buffer="",answer="";
   const consume=line=>{if(!line.startsWith("data:"))return;const raw=line.slice(5).trim();if(!raw||raw==="[DONE]")return;try{const data=JSON.parse(raw),delta=data.choices?.[0]?.delta?.content;if(typeof delta==="string"&&delta){answer+=delta;setMessages(current=>current.map(message=>message.id===assistantId?{...message,text:answer}:message));}}catch{/* Ignore incomplete JSON lines. */}};
   while(true){const{value,done}=await reader.read();buffer+=done?decoder.decode():decoder.decode(value,{stream:true});const lines=buffer.split("\n");buffer=lines.pop()||"";lines.forEach(consume);if(done){if(buffer)consume(buffer);break;}}
   if(!answer.trim())throw Error("AI가 빈 응답을 반환했습니다.");if(preferences.autoRead)speak(answer);
  }catch(e){if(!controller.signal.aborted){setError(String(e.message||e));setMessages(current=>current.filter(message=>message.id!==assistantId||message.text));}}
  finally{setRunning(false);abort.current=null;}
 }
 function stop(){abort.current?.abort();setRunning(false);}
 function newChat(){abort.current?.abort();go(aiRoute({...context,fresh:Date.now()}));}
 function openThread(record){go(aiRoute({...record.context,record:record.id}));}
 return <div className="ai-consult-page">
  <div className="ai-heading"><div className="ai-title"><RiverAvatar size={43}/><div><small>HITEL RIVER</small><h1>리버 AI 상담</h1></div></div><button onClick={()=>setHistoryOpen(v=>!v)}><Clock size={18}/>기록</button><button onClick={newChat}><Plus size={18}/>새 상담</button></div>
  {context.service&&<div className="ai-context-card">{config&&<img src={categoryImage(config.id)} alt=""/>}<div><small>상담 중인 서비스 · {statusLabel(meta.status)}</small><b>{context.service}</b>{context.provider&&<span>{context.provider}</span>}{context.expert&&<span>{context.expert}</span>}{context.option&&<span>{context.option}</span>}{context.price&&<strong>{context.price}</strong>}</div>{context.source&&<button onClick={()=>go(context.source)}>서비스 보기</button>}</div>}
  {historyOpen&&<div className="ai-history"><div><b>최근 상담·예약</b><button aria-label="상담 기록 닫기" onClick={()=>setHistoryOpen(false)}><X size={18}/></button></div>{history.length?history.map(record=><button key={record.id} onClick={()=>openThread(record)}><span>{record.title}</span><small>{statusLabel(record.status)} · {new Date(record.updatedAt).toLocaleString("ko-KR")}</small></button>):<p>저장된 상담 기록이 없습니다.</p>}</div>}
  <div className="ai-messages" ref={scroll} aria-live="polite">
   {messages.map(message=><article key={message.id} className={"ai-message "+message.role}><span>{message.role==="assistant"?"리버":"나"}</span><div>{message.photos?.length>0&&<div className="ai-message-photos">{message.photos.map((photo,index)=><img key={index} src={photo.url} alt={photo.name}/>)}</div>}<p>{message.text||(running?"답변을 준비하고 있습니다…":"")}</p></div></article>)}
   {planner&&<form className="ai-plan-card" onSubmit={persistPlan}><div><RiverAvatar size={38}/><span><small>대화 안에서 진행</small><h2>리버 예약·일정 상담</h2></span><button type="button" aria-label="예약·일정 카드 닫기" onClick={()=>setPlanner(false)}><X size={18}/></button></div><p>카테고리와 업체마다 필요한 조건이 다를 수 있습니다. 입력한 내용은 제공처에 바로 전송하지 않고 예약 요청 초안으로 저장합니다.</p><label>희망 날짜<input type="date" min={localToday()} value={bookingDraft.date} onChange={event=>setBookingDraft({...bookingDraft,date:event.target.value})}/></label><label>희망 시간<select value={bookingDraft.time} onChange={event=>setBookingDraft({...bookingDraft,time:event.target.value})}><option value="협의">제공처와 시간 협의</option><option value="오전">오전 희망</option><option value="오후">오후 희망</option><option value="저녁">저녁 희망</option></select></label><label>요청 메모<textarea maxLength={300} value={bookingDraft.note} onChange={event=>setBookingDraft({...bookingDraft,note:event.target.value})} placeholder="개인정보·건강정보·계정정보는 입력하지 마세요"/></label><button type="submit">예약 요청 초안 저장</button><small>실제 예약 가능 여부와 접수·확정은 제공처가 확인해야 합니다.</small></form>}
   {cancelPanel&&<div className="ai-cancel-card"><h2>취소 요청을 확인해 주세요</h2><p>{context.service||"이 서비스"}{meta.booking?.date?` · ${meta.booking.date} ${meta.booking.time}`:""}</p><p>현재 제공처 취소 연동이 없으므로 실제 취소가 아니라 <b>취소 요청 초안</b>으로 저장합니다.</p><button onClick={persistCancellation}>취소 요청 초안 저장</button><button onClick={()=>setCancelPanel(false)}>기존 상태 유지</button></div>}
   {running&&<button className="ai-stop" onClick={stop}><Square size={13} fill="currentColor"/>응답 중지</button>}{error&&<div className="ai-error" role="alert">{error}</div>}
  </div>
  <div className="ai-bottom">
   {context.service&&<div className="ai-conversation-actions"><button onClick={()=>{setPlanner(true);setCancelPanel(false);}}>예약·일정 상담</button>{meta.status!=="consulting"&&<button onClick={()=>{setPlanner(true);setCancelPanel(false);}}>저장 정보 수정</button>}</div>}
   <div className="ai-tools"><span>상담·예약·변경·취소를 한 대화에서 관리</span><button onClick={readAloud}><Volume2 size={17}/>읽어 주기</button></div>
   {photos.length>0&&<div className="ai-photo-previews">{photos.map((photo,index)=><span key={index}><img src={photo.url} alt={photo.name}/><button aria-label={photo.name+" 삭제"} onClick={()=>setPhotos(current=>current.filter((_,i)=>i!==index))}><X size={14}/></button></span>)}</div>}
   <form className="ai-composer" onSubmit={send}><textarea rows={1} aria-label="AI 상담 질문" placeholder="서비스·예약·변경·취소에 대해 리버에게 말해 보세요" value={text} onChange={event=>setText(event.target.value)} onKeyDown={event=>{if(event.key==="Enter"&&!event.shiftKey&&!event.nativeEvent.isComposing){event.preventDefault();send();}}}/><div><button type="button" aria-label="사진 앨범" onClick={()=>file.current?.click()}><ImagePlus size={21}/></button><button type="button" aria-label="카메라 촬영" onClick={()=>camera.current?.click()}><Camera size={21}/></button>{preferences.voiceInput&&<button type="button" aria-label="음성 입력" onClick={speech}><Mic size={21}/></button>}<span/><button className="ai-send" type={running?"button":"submit"} aria-label={running?"응답 중지":"보내기"} onClick={running?stop:undefined} disabled={!running&&!text.trim()&&!photos.length}>{running?<Square size={15} fill="currentColor"/>:<ArrowUp size={21}/>}</button></div></form>
   <input ref={file} hidden type="file" accept="image/*" multiple onChange={choose}/><input ref={camera} hidden type="file" accept="image/*" capture="environment" onChange={choose}/><small className="ai-disclaimer">리버는 실제 가격·가능 일정·접수·확정·취소 완료를 임의로 만들지 않습니다. 중요한 정보는 제공처에 다시 확인하세요.</small>
  </div>
 </div>;
}


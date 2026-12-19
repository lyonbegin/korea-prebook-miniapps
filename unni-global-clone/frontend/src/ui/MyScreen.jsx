import React,{useEffect,useState} from "react";
import {CalendarDays,ChevronRight,Heart,MapPin,Plus,Trash2} from "lucide-react";
import {cloneActivity,deleteActivity,lastMessage,readActivities,statusLabel} from "../lib/activityStore";
import {readComparisons,readLikes,readRecent} from "../lib/platformStore";
import {CATEGORY_MAP} from "../lib/categoryConfig";
import {aiRoute} from "../lib/platformContext";
import RiverConcierge from "./RiverConcierge";

const paramsOf=route=>new URLSearchParams(route.split("?")[1]||"");
const localToday=()=>{const now=new Date();return `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,"0")}-${String(now.getDate()).padStart(2,"0")}`;};
const categoryName=id=>CATEGORY_MAP[id]?.name||"서비스";
const dateLabel=value=>value?new Date(value+"T12:00:00").toLocaleDateString("ko-KR",{month:"long",day:"numeric",weekday:"short"}):"";
function openRecord(go,record,intent=""){go(aiRoute({...record.context,record:record.id,intent}));}
function copyRecord(go,record,mode){const copy=cloneActivity(record.id,mode);if(copy)go(aiRoute({...copy.context,record:copy.id,intent:mode==="rebook"?"plan":""}));}
function saveCalendar(record){
  if(record.status!=="confirmed"||!record.booking?.date)return;
  const day=record.booking.date.replaceAll("-","");
  const body=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//HITEL//River//KO","BEGIN:VEVENT","UID:"+record.id+"@hitel.local","DTSTART;VALUE=DATE:"+day,"SUMMARY:"+record.title,"DESCRIPTION:HITEL에 저장된 확정 예약",...(record.context.provider?["LOCATION:"+record.context.provider]:[]),"END:VEVENT","END:VCALENDAR"].join("\r\n");
  const url=URL.createObjectURL(new Blob([body],{type:"text/calendar;charset=utf-8"})),link=document.createElement("a");link.href=url;link.download="HITEL-"+record.booking.date+".ics";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}

function RecordActions({record,go,onDelete}){
  const status=record.status;
  return <div className="my-record-actions">
    {status==="consulting"&&<><button className="primary" onClick={()=>openRecord(go,record)}>상담 이어하기</button>{record.context.service&&<button onClick={()=>openRecord(go,record,"plan")}>예약·일정 상담</button>}</>}
    {status==="draft"&&<><button className="primary" onClick={()=>openRecord(go,record,"modify")}>리버와 수정</button><button onClick={()=>openRecord(go,record)}>상담 이어하기</button></>}
    {status==="modification_draft"&&<><button className="primary" onClick={()=>openRecord(go,record,"modify")}>변경 상담 이어하기</button><button onClick={()=>openRecord(go,record,"cancel")}>취소 요청</button></>}
    {status==="submitted"&&<><button className="primary" onClick={()=>openRecord(go,record,"status")}>진행 상태 확인</button><button onClick={()=>openRecord(go,record,"modify")}>변경 상담</button><button onClick={()=>openRecord(go,record,"cancel")}>취소 요청</button></>}
    {status==="confirmed"&&<><button className="primary" onClick={()=>openRecord(go,record,"modify")}>일정·옵션 변경</button><button onClick={()=>openRecord(go,record,"cancel")}>예약 취소 상담</button><button onClick={()=>saveCalendar(record)}>캘린더 저장</button></>}
    {(status==="completed"||status==="cancelled")&&<><button className="primary" onClick={()=>copyRecord(go,record,"rebook")}>재예약</button><button onClick={()=>copyRecord(go,record,"reconsult")}>재상담</button></>}
    {status==="failed"&&<><button className="primary" onClick={()=>openRecord(go,record,"retry")}>중단 단계부터 재시도</button><button onClick={()=>copyRecord(go,record,"reconsult")}>재상담</button></>}
    {status==="cancellation_draft"&&<><button className="primary" onClick={()=>openRecord(go,record,"cancel")}>취소 상담 이어하기</button><button onClick={()=>copyRecord(go,record,"reconsult")}>재상담</button></>}
    {record.context.source&&<button onClick={()=>go(record.context.source)}>서비스 보기</button>}
    <button className="my-delete" aria-label={record.title+" 기록 삭제"} onClick={onDelete}><Trash2 size={15}/>기록 삭제</button>
  </div>;
}

function ActivityRecord({record,go,deleteId,setDeleteId}){
  const config=CATEGORY_MAP[record.context.category],last=lastMessage(record);
  return <article className={"my-activity-record status-"+record.status} data-record-id={record.id}>
    <div className="my-record-top"><span className="hp-status">{statusLabel(record.status)}</span><small>{new Date(record.updatedAt).toLocaleString("ko-KR")}</small></div>
    <h3>{record.title}</h3><p className="my-record-service">{categoryName(record.context.category)}{record.context.provider?" · "+record.context.provider:""}</p>
    {record.originalStatus&&["modification_draft","cancellation_draft"].includes(record.status)&&<p className="my-original-status">제공처의 기존 상태: {statusLabel(record.originalStatus)} · 요청 초안은 미전송</p>}
    {record.context.option&&<p className="my-record-option">옵션 · {record.context.option}</p>}
    {record.booking?.date&&<p className="my-record-date"><CalendarDays size={16}/>{dateLabel(record.booking.date)} · {record.booking.time||"시간 협의"}</p>}
    <p className="my-last-message">{last}</p>
    <RecordActions record={record} go={go} onDelete={()=>setDeleteId(record.id)}/>
    {deleteId===record.id&&<div className="my-delete-confirm" role="alert"><b>이 기기의 기록을 삭제할까요?</b><p>제공처의 실제 예약을 취소하는 것은 아닙니다.</p><button onClick={()=>{deleteActivity(record.id);setDeleteId("");}}>기록 삭제</button><button onClick={()=>setDeleteId("")}>유지</button></div>}
    <details className="my-record-details"><summary>상담 요약·확인 항목</summary><p>{last}</p>{config&&<ul>{config.details.slice(0,4).map(field=><li key={field}>{field} · 제공처 확인 필요</li>)}</ul>}<small>AI 상담 내용과 제공처가 실제 확인한 정보는 구분해야 합니다.</small></details>
    <details className="my-record-details"><summary>진행 기록 {record.timeline.length}</summary><ol className="my-timeline">{record.timeline.slice().reverse().map(item=><li key={item.id}><b>{item.label}</b><small>{new Date(item.at).toLocaleString("ko-KR")}</small></li>)}</ol></details>
  </article>;
}

export default function MyScreen({go,route}){
  const initial=paramsOf(route).get("tab")||"activity",[tab,setTab]=useState(initial),[version,setVersion]=useState(0),[deleteId,setDeleteId]=useState("");
  useEffect(()=>setTab(initial),[initial]);
  useEffect(()=>{const reload=()=>setVersion(v=>v+1);window.addEventListener("hitel:activitychange",reload);return()=>window.removeEventListener("hitel:activitychange",reload);},[]);
  const records=readActivities(),likes=readLikes(),recent=readRecent(),comparisons=readComparisons(),today=localToday();
  const attention=records.filter(x=>["draft","modification_draft","failed","cancellation_draft"].includes(x.status));
  const upcoming=records.filter(x=>x.booking?.date&&x.booking.date>=today&&!["cancelled","completed","cancellation_draft"].includes(x.status)).sort((a,b)=>a.booking.date.localeCompare(b.booking.date));
  const choose=value=>{setTab(value);setDeleteId("");};
  return <div className="hp-page hp-my-page" data-version={version}>
    <div className="hp-list-heading"><div><small>리버와 함께한 내 서비스 관리</small><h1>MY</h1></div><button onClick={()=>go("/ai")}><Plus size={16}/>새 상담</button></div>
    <div className="hp-my-summary"><button onClick={()=>choose("activity")}><b>{attention.length}</b><span>확인할 일</span></button><button onClick={()=>choose("activity")}><b>{upcoming.length}</b><span>다가오는 일정</span></button><button onClick={()=>choose("saved")}><b>{likes.length}</b><span>관심 서비스</span></button></div>
    {attention.length>0&&<section className="my-attention"><div className="my-section-title"><h2>지금 확인할 것</h2><span>{attention.length}건</span></div>{attention.slice(0,3).map(record=><button key={record.id} onClick={()=>openRecord(go,record,record.status==="draft"||record.status==="modification_draft"?"modify":record.status==="failed"?"retry":"cancel")}><span><b>{record.title}</b><small>{statusLabel(record.status)} · {lastMessage(record)}</small></span><ChevronRight size={18}/></button>)}</section>}
    {upcoming.length>0&&<section className="my-upcoming"><div className="my-section-title"><h2>다가오는 일정</h2><span>{upcoming.length}건</span></div>{upcoming.slice(0,3).map(record=><article key={record.id}><div><small>{statusLabel(record.status)}</small><h3>{dateLabel(record.booking.date)} · {record.booking.time}</h3><p>{record.title}{record.context.provider?" · "+record.context.provider:""}</p></div><div><button onClick={()=>openRecord(go,record)}>리버와 관리</button>{record.status==="confirmed"&&<button onClick={()=>saveCalendar(record)}>캘린더</button>}{record.status==="confirmed"&&record.context.address&&<a href={"https://www.google.com/maps/search/?api=1&query="+encodeURIComponent(record.context.address)} target="_blank" rel="noopener noreferrer"><MapPin size={14}/>길찾기</a>}</div></article>)}</section>}
    <div className="hp-tabs my-tabs"><button className={tab==="activity"?"active":""} onClick={()=>choose("activity")}>상담·예약 관리</button><button className={tab==="saved"?"active":""} onClick={()=>choose("saved")}>관심 서비스</button><button className={tab==="library"?"active":""} onClick={()=>choose("library")}>최근·비교</button></div>
    {tab==="activity"&&(records.length?<div className="my-activity-list">{records.map(record=><ActivityRecord key={record.id} record={record} go={go} deleteId={deleteId} setDeleteId={setDeleteId}/>)}</div>:<div className="my-empty"><RiverConcierge compact onClick={()=>go("/ai")}/><h2>아직 리버와 나눈 상담이 없어요</h2><p>상담한 내용과 예약 요청 초안을 저장하고, 수정·취소·재상담까지 이어서 관리할 수 있습니다.</p><button onClick={()=>go("/")}>서비스 먼저 찾아보기</button></div>)}
    {tab==="saved"&&(likes.length?<div className="hp-saved-records">{likes.map(item=><article key={item.path}><button onClick={()=>go(item.path)}><Heart size={18} fill="#fa5a33"/><span><b>{item.title}</b><small>{categoryName(item.categoryId)}</small></span><ChevronRight size={17}/></button><button onClick={()=>go(aiRoute({category:item.categoryId,service:item.title,serviceId:item.id,source:item.path}))}>리버에게 묻기</button></article>)}</div>:<div className="my-empty"><Heart size={28}/><h2>관심 서비스가 없습니다</h2><p>서비스 카드의 하트를 누륵면 이곳에서 다시 찾고 리버에게 바로 물어볼 수 있습니다.</p><button onClick={()=>go("/")}>서비스 찾기</button></div>)}
    {tab==="library"&&<div className="my-library">
      <section><div className="my-section-title"><h2>최근 본 서비스</h2><span>{recent.length}건</span></div>{recent.length?recent.map(item=><article key={item.path}><button onClick={()=>go(item.path)}><span><b>{item.title}</b><small>{categoryName(item.categoryId)} · {new Date(item.viewedAt).toLocaleDateString("ko-KR")}</small></span><ChevronRight size={17}/></button><button onClick={()=>go(aiRoute({category:item.categoryId,service:item.title,source:item.path}))}>리버에게 묻기</button></article>):<p className="my-library-empty">상세 페이지를 열어 본 서비스가 여기에 표시됩니다.</p>}</section>
      <section><div className="my-section-title"><h2>저장된 비교</h2><span>{comparisons.length}건</span></div>{comparisons.length?comparisons.map(item=><article key={item.id}><button onClick={()=>go(item.path)}><span><b>{item.itemTitles.join(" · ")}</b><small>{categoryName(item.categoryId)} · {item.itemTitles.length}개 비교</small></span><ChevronRight size={17}/></button><button onClick={()=>go(aiRoute({category:item.categoryId,service:item.itemTitles.join(", "),source:item.path}))}>차이점 상담</button></article>):<p className="my-library-empty">비교 화면에서 확인한 조합이 저장됩니다.</p>}</section>
    </div>}
    <p className="hp-data-note">MY 기록은 현재 브라우저에 저장됩니다. 예약 요청 초안·취소 요청 초안은 제공처에 전송되지 않으며, 실제 접수·확정·취소는 연동된 제공처 결과로만 표시됩니다.</p>
  </div>;
}

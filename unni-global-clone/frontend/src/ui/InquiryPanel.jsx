import React,{useEffect,useState} from "react";
import {X,Trash2} from "lucide-react";
import "../inquiries.css";
const KEY="unni_local_drafts_v1";
const read=()=>{try{return JSON.parse(localStorage.getItem(KEY)||"[]")}catch{return[]}};
const save=x=>localStorage.setItem(KEY,JSON.stringify(x.slice(0,50)));
export function InquiryPanel({open,onClose,selection,title,route}){
 const [saved,setSaved]=useState(false),[date,setDate]=useState("");
 useEffect(()=>{if(open){setSaved(false);setDate("")}},[open,route]);
 if(!open)return null;
 return <div className="iq-overlay"><section className="iq-panel" role="dialog" aria-modal="true" aria-label="Local consultation draft">
 <header><strong>상담·예약 초안</strong><button onClick={onClose} aria-label="Close inquiry"><X size={22}/></button></header>
 <div className="iq-form"><strong>{title}</strong>{selection?.option?.title&&<p>{selection.option.title}</p>}
 <p className="iq-warning">이 기기에만 저장됩니다. 병원 전송과 예약 확정은 이루어지지 않습니다.</p>
 {selection?.medical&&(selection.source?<a href={selection.source} target="_blank" rel="noreferrer">원문에서 {selection.option.title} 가능 여부 확인 ↗</a>:<button className="clinic-card" onClick={selection.choose}>{selection.option.title==="비대면진료"?"의료진":"병원"} 선택하기 →</button>)}
 <label>희망일 (선택)<input type="date" value={date} onChange={e=>setDate(e.target.value)}/></label>
 <button className="iq-submit" disabled={saved} onClick={()=>{save([{id:crypto.randomUUID(),title,route,date,option:selection?.option?.title||"",createdAt:new Date().toISOString()},...read()]);setSaved(true)}}>{saved?"이 기기에 저장했습니다":"초안 저장"}</button>
 </div></section></div>;
}
export function InquiriesScreen(){const [items,setItems]=useState(read);return <section className="iq-list-screen"><h1>내 상담·예약 초안</h1><p>이 기기에만 저장된 초안입니다. 예약이 확정되지 않았습니다.</p>{items.map(x=><div className="iq-record" key={x.id}><b>{x.title}</b><span>{x.option} {x.date}</span><button className="iq-delete" onClick={()=>{const next=items.filter(y=>y.id!==x.id);save(next);setItems(next)}}><Trash2 size={15}/> 삭제</button></div>)}{!items.length&&<p>저장된 초안이 없습니다.</p>}</section>}

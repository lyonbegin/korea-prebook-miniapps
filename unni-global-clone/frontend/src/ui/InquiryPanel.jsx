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
 <header><strong>Consultation draft</strong><button onClick={onClose} aria-label="Close inquiry"><X size={22}/></button></header>
 <div className="iq-form"><strong>{title}</strong>{selection?.option?.title&&<p>{selection.option.title}</p>}
 <p className="iq-warning">Saved only on this device. Nothing is sent to a clinic or server. No appointment is confirmed. Do not enter personal or medical information.</p>
 <label>Preferred date (optional)<input type="date" value={date} onChange={e=>setDate(e.target.value)}/></label>
 <button className="iq-submit" disabled={saved} onClick={()=>{save([{id:crypto.randomUUID(),title,route,date,option:selection?.option?.title||"",createdAt:new Date().toISOString()},...read()]);setSaved(true)}}>{saved?"Draft saved on this device":"Save local draft"}</button>
 </div></section></div>;
}
export function InquiriesScreen(){const [items,setItems]=useState(read);return <section className="iq-list-screen"><h1>My local drafts</h1><p>Not transmitted. No reservation or clinic reply is available.</p>{items.map(x=><div className="iq-record" key={x.id}><b>{x.title}</b><span>{x.option} {x.date}</span><button className="iq-delete" onClick={()=>{const next=items.filter(y=>y.id!==x.id);save(next);setItems(next)}}><Trash2 size={15}/> Delete draft</button></div>)}{!items.length&&<p>No local drafts.</p>}</section>}

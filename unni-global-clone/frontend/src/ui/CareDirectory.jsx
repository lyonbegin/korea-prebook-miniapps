import React from "react";
import {ChevronRight} from "lucide-react";
import {aiRoute} from "../lib/platformContext";
import RiverConcierge from "./RiverConcierge";
const clean=v=>String(v||"").replaceAll("나만의닥터","").replace(/[| ]+$/,"").trim();
const title=p=>clean(p.headline||p.title)||decodeURIComponent(p.path.split("/").pop());
export default function CareDirectory({data,route,go}){
 const {services,topics=[]}=data.medical,[path,query]=route.split("?"),params=new URLSearchParams(query);
 const category=path==="/care/health"?"medicine":path==="/care/health-landing"?"healthLab":path==="/care/telemedicine"?"telemedicine":"medical-cost";
 const label={medicine:"의약품 정보",healthLab:"건강 정보",telemedicine:"비대면진료","medical-cost":"가격 비교"}[category];
 const rows=topics.filter(p=>p.path.startsWith("/"+category+"/")),page=topics.find(p=>p.path===params.get("topic"));
 const visits=[...new Set(services.filter(s=>s.doctor).map(s=>s.tags))];
 const button=(name,url,key=url)=><button className="hh-row" key={key} onClick={()=>go(url)}>{name}<ChevronRight size={17}/></button>;
 const open=p=>path+"?topic="+encodeURIComponent(p.path);
 const heading=page?title(page):label;
 return <section className="home-section care-directory">
  <div className="section-heading"><h2>{heading}</h2><button onClick={()=>go(page?path:"/category/medical")}>{page?label:"의료·건강"}</button></div>
  {page?<><p className="small-muted">저장된 공개 정보입니다. 현재 가격과 진료 가능 여부는 달라질 수 있습니다.</p>
   {page.tables.map(({headers,rows},i)=>rows.length>0&&<div className="d2-scroll-table" key={i}><table>{page.path.startsWith("/medical-cost/")&&page.tables.length===2&&<caption style={{textAlign:"left",fontWeight:700,paddingBottom:8}}>{page.path.endsWith("/다이어트약")?(i===0?"경구약 가격":"주사제 가격"):i===0?"병원 처방 진료비":"약국 약 가격"}</caption>}<thead><tr>{headers.map((h,j)=><th key={j}>{clean(h)}</th>)}</tr></thead><tbody>{rows.map((r,j)=><tr key={j}>{r.map((v,k)=><td key={k}>{clean(v)}</td>)}</tr>)}</tbody></table></div>)}
   {!page.tables.length&&<p>{clean(page.title)!==heading&&clean(page.title)} 저장된 항목과 관련 자료만 표시합니다.</p>}
   {page.links.map((l,i)=>{
    const id=l.path.match(/hospital_id=(\d+)/)?.[1],match=topics.find(t=>t.path===l.path&&t.path!==page.path);
    if(id)return button(clean(l.label),"/medical?type=clinic&id=mdh-"+id,i);
    if(match)return button(title(match),open(match),i);
    return l.path.startsWith("/"+category+"/")&&l.label&&<p className="d2-para" key={i}>{clean(l.label)}</p>;
   })}
   </>:category==="telemedicine"?<>
   <p>진료받으실 증상이나 진료과를 선택해 주세요.</p>
   <div className="category-scroll care-topics">{visits.map(t=><button key={t} onClick={()=>go("/medical?topic="+encodeURIComponent(t))}>{t.replaceAll("-"," · ")}</button>)}</div>
   </>:<>
   {category==="medical-cost"&&<div className="category-scroll care-topics">{["시술비","진료비","검사비","약 가격"].map(c=><button key={c} onClick={()=>go("/medical?cost="+encodeURIComponent(c))}>{c}</button>)}</div>}
   {category==="healthLab"&&<>{button("건강 칼럼","/contents")}{button("의약품 정보","/care/health")}</>}
   {rows.map(p=>button(title(p),open(p)))}
   </>}
  <RiverConcierge className="hp-river-inline" onClick={()=>go(aiRoute({category:"medical",service:heading,source:route}))}/>
 </section>;
}

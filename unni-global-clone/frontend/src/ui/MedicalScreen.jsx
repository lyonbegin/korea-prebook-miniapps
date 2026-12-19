import {EventDetailV2,HospitalDetailV2,DoctorDetailV2,Block,Header} from "./DetailV2";
import {isLiked,toggleLike,trackRecent} from "../lib/platformStore";
import React,{useEffect,useState} from "react";
import {ChevronRight,Stethoscope,Eye,Baby,Pill,ClipboardList,Sparkles} from "lucide-react";
import {aiRoute} from "../lib/platformContext";

// The same category, list, detail and price controls use source-specific fields.
export const groups=[
 ["성형외과","Face Contour",/성형외과|plastic surgery|rhinoplasty|blepharoplasty|facial contour/i],
 ["피부과","Skin",/피부과|dermatology|skin|potenza|rejuran|acne|여드름/i],
 ["눈성형","Eye",/eyelid|blepharoplasty|canthoplasty|ptosis|눈성형/i],
 ["코성형","Rhinoplasty",/rhinoplasty|nose|nasal|코성형/i],
 ["리프팅","Lifting",/lift|ulther|thermage|shurink|리프팅/i],
 ["보톡스","Botox",/botox|botulinum|보톡스/i],
 ["필러","Filler",/filler|필러/i],
 ["모발이식","Hair",/hair transplant|hairline|모발이식/i],
 ["탈모","Hair",/hair transplant|hairline|scalp|hair loss|탈모|모발이식/i],
 ["다이어트","Body",/weight loss|diet|fat dissolving|다이어트|마운자로|위고비|삭센다/i],
 ["여드름",Sparkles,/acne|여드름|이소티논/i],
 ["치과","Dental",/dental|teeth|tooth|veneers|dentist|치과/i],
 ["내과",Stethoscope,/내과|고혈압|고지혈증|감기|독감|과민성대장/],
 ["안과",Eye,/안과|녹내장|lasik|lasek|ophthalm/i],
 ["소아과",Baby,/소아과|소아청소년과/],
 ["검진",ClipboardList,/검진|검사|MRI|checkup|screening/i],
 ["약국",Pill,/약국|약 가격/]
];
const tabs=["시술 및 진료","병원","의료진","치료 후기"];
const costs=["시술비","진료비","검사비","약 가격"];
const actions=["병원상담","비대면진료","방문예약"];
const hair=["모발이식","탈모 진료","두피관리","약 가격정보"];
const fees={"Anesthetic Fees":"마취비","Aftercare Fees":"사후관리비",VAT:"부가세",Included:"포함",None:"없음"};
const review=x=>[x.rating&&"평점 "+x.rating,x.reviews&&"후기 "+x.reviews+"건"].filter(Boolean).join(" · ");
const money=x=>x.options?.[0]?.[1];
const empty="저장된 정보가 없습니다.";
function Section({title,children}){
 return <section className="home-section"><div className="section-heading"><h2>{title}</h2></div>{children}</section>;
}
function Choices({labels,value,select}){
 return <div className="category-scroll" style={{flexWrap:"wrap",padding:"6px 0 12px"}}>{labels.map(label=>
  <button key={label} className={value===label?"active":""} aria-pressed={value===label} onClick={()=>select(label)}>{label}</button>)}</div>;
}
function Row({title,info,image,onClick}){
 return <button className="clinic-card" onClick={onClick}>
 {image&&<img src={image} loading="lazy" alt="" width="64" height="64" style={{borderRadius:12,objectFit:"cover"}}/>}
 <span style={{flex:1,minWidth:0,overflowWrap:"anywhere"}}><strong>{title}</strong>{info&&<small style={{display:"block",marginTop:5,color:"#596579",lineHeight:1.55}}>{info}</small>}</span>
 <ChevronRight size={16}/></button>;
}
function Field({name,value}){
 return <div style={{padding:"12px 0",borderBottom:"1px solid #eee",lineHeight:1.6,fontSize:14}}><strong>{name}</strong><div>{value||empty}</div></div>;
}
export function MedicalScreen({data:{medical:{services,clinics,providers,pricing,topics=[]},icons},params,go}){
 const [limit,more]=useState(12),[q,search]=useState(params.get("q")||"");
 const get=k=>params.get(k)||"";
 const topic=get("topic"),items=get("items").split(",").filter(Boolean);
 const group=groups.find(g=>g[0]===get("group")),name=topic||group?.[0]||"전체";
 const sub=get("sub"),tab=get("tab")||tabs[0],cost=get("cost"),type=get("type");
 const lens=({"모발이식":groups[7][2],"탈모 진료":/탈모/,"두피관리":/scalp/i})[sub]||group?.[2];
 const byClinic=new Map(clinics.map(x=>[x.id,x])),byDoctor=new Map(providers.map(x=>[x.id,x]));
 const buckets={service:services,clinic:clinics,doctor:providers};
 const item=Object.hasOwn(buckets,type)?buckets[type].find(x=>x.id===get("id")):null;
 const route=patch=>{
  const p=new URLSearchParams(params);
  for(const [k,v] of Object.entries(patch))v?p.set(k,v):p.delete(k);
  return "/medical"+(p.size?"?"+p:"");
 };
 const change=patch=>go(route({type:null,id:null,cost:null,items:null,...patch}));
 const open=(kind,x)=>go(x.original||route({type:kind,id:x.id,visit:item?.doctor&&kind!=="service"?item.id:null,optionIndex:null}));
 const relevant=x=>topic?[x.tags].flat().includes(topic):!lens||lens.test([x.name,x.tags,x.options?null:x.info].join(" "));
 const hits=x=>[x.name,x.info,x.specialty,x.tags,byClinic.get(x.clinic)?.name].join(" ").toLowerCase().includes(q.trim().toLowerCase());
 const selectedServices=services.filter(x=>relevant(x)&&(!items.length||items.includes(x.id)));
 const linked=x=>type==="clinic"?x.clinic===item.id:type==="doctor"?x.doctor===item.id:false;
 const row=(kind,x,info)=><Row key={kind+x.id} title={x.name} info={info||[byClinic.get(x.clinic)?.name,money(x),review(x)||(!x.doctor&&x.info)].filter(Boolean).join(" · ")} image={x.image} onClick={()=>open(kind,x)}/>;
 const chooseGroup=g=>go("/medical?"+new URLSearchParams({group:g,tab:g==="약국"?"병원":g==="검진"?"가격 비교":tabs[0],...(g==="검진"?{cost:"검사비"}:{})}));
 const listKind=tab==="병원"?"clinic":tab==="의료진"?"doctor":"service";
 const reviews=tab==="치료 후기";
 const rows=(reviews?[...services,...providers,...clinics].filter(x=>review(x)):buckets[listKind]).filter(x=>relevant(x)&&hits(x));
 const visit=services.find(x=>x.id===get("visit")&&(type==="doctor"?x.doctor===item?.id:type==="clinic"&&x.clinic===item?.id));
 const subject=visit?.name||item?.name||[name,sub].filter(Boolean).join(" · ");
 const target=type==="doctor"?item:byDoctor.get(visit?.doctor||item?.doctor);
 const clinic=type==="clinic"?item:byClinic.get(item?.clinic);
 const related=item?services.filter(linked):[];
 const doctors=item?providers.filter(linked):[];
 const setAction=(intent,option)=>go(aiRoute({category:"medical",service:subject,serviceId:visit?.id||item?.id,provider:clinic?.name,providerId:clinic?.id,expert:target?.name,expertId:target?.id,price:option?.prices?.salePrice||(item&&money(visit||item)),option:option?.title||(visit||item)?.options?.[0]?.[0],intent,source:route({})}));
 const prices=pricing.filter(p=>!items.length&&p.kind===cost&&(topic?p.title.includes(topic):relevant({name:p.title})||name==="약국"&&cost==="약 가격")&&hits({name:p.title}));
 const options=selectedServices.filter(x=>hits(x)&&(x.doctor?"진료비":"시술비")===cost)
   .flatMap(x=>x.options.map(([title,value],i)=>({x,title,value,i})))
   .sort((a,b)=>a.value.startsWith("$")-b.value.startsWith("$")||Number(a.value.replace(/\D/g,""))-Number(b.value.replace(/\D/g,"")));
 const lookup=<form className="listing-search" onSubmit={e=>e.preventDefault()}><input aria-label="결과 검색" placeholder="이름이나 항목으로 검색" value={q} onChange={e=>{search(e.target.value);more(12)}}/>{q&&<button type="button" onClick={()=>search("")}>지우기</button>}</form>;
 const priceButtons=<Choices labels={topic?["진료비",...(pricing.some(p=>p.kind==="약 가격"&&p.title.includes(topic))?["약 가격"]:[])]:costs} value={cost} select={v=>change({cost:v,tab:"가격 비교"})}/>;
 const path=item?.original||route({});
 const [liked,setLiked]=useState(()=>isLiked(path));
 const entry={title:item?.name,categoryId:"medical",path};
 useEffect(()=>{if(item)trackRecent(entry)},[path]);
 if(item){
  const Screen=type==="clinic"?HospitalDetailV2:type==="doctor"?DoctorDetailV2:EventDetailV2;
  const label=type==="doctor"?"의료진":type==="clinic"?(item.id.startsWith("mdp-")?"약국":"병원"):(item.doctor?"비대면진료":"시술·진료");
  const tags=Array.isArray(item.tags)?[...new Set(item.tags)].slice(0,12):[];
  const pricesForClinic=type==="clinic"?topics.filter(p=>p.path.startsWith("/medical-cost/")&&p.links.some(l=>l.path==="/hospital/detail?hospital_id="+item.id.replace(/^mdh-/,""))):[];
  const about={text:item.info==="병원 정보"&&pricesForClinic.length?"가격 비교 자료에 등록된 의료기관입니다. 아래에서 항목별 가격표를 확인하실 수 있습니다.":item.info||item.specialty||item.name};
  const infoRows=(item.fees||[]).map(f=>({label:fees[f.label]||f.label,value:fees[f.value]||f.value}));
  if(item.duration)infoRows.push({label:"소요시간",value:item.duration+"분"});
  if(item.notes)infoRows.push({label:"회복기간",value:item.notes+"일"});
  const detail={media:{gallery:item.image?[{url:item.image}]:[],detail:[]},stats:{rating:item.rating||target?.rating,reviews:item.reviews||target?.reviews},hospital:{about,specialties:pricesForClinic.length?[]:tags},
    sections:{about,info:infoRows.length?{text:"상세 정보"}:null},infoRows,clinic:clinic?{name:clinic.name,path:clinic.original||route({type:"clinic",id:clinic.id,visit:item.doctor?item.id:get("visit")})}:null,
    options:(item.options||[]).map(([title,value],i)=>({title,index:i+1,prices:{salePrice:value}})),initialOptionIndex:Math.max(0,Number(get("optionIndex"))-1)||0};
  const extra=<Block id="d2-related"><Header>관련 정보</Header>
    {type==="doctor"&&<button className="demo-link" onClick={()=>setLiked(toggleLike(entry))}>{liked?"저장됨":"관심등록"}</button>}
    {type==="doctor"&&clinic&&row("clinic",clinic)}
    {type==="service"&&target&&row("doctor",target)}
    {pricesForClinic.map(p=><Row key={p.path} title={p.path.split("/").pop()+" 가격표"} info="전국 가격 비교" onClick={()=>go("/care/medical-cost?topic="+encodeURIComponent(p.path))}/>)}
    {doctors.map(x=>row("doctor",x))}
    {related.map(x=>row("service",x))}
    {item.options&&!item.options.length&&<p>저장된 가격 정보가 없습니다.</p>}
    <p className="small-muted">저장된 공개 정보 기준입니다.</p>
    <Header>가격 비교</Header>{priceButtons}<Choices labels={label==="약국"?["약국 문의"]:actions} select={setAction}/>
  </Block>;
  const model={label,pageTitle:item.name,detail,extra,doctorSpecialties:tags,sections:item.specialty?[{title:"전문 분야",description:item.specialty}]:[]};
  return <Screen data={model} go={go} route={path} isSaved={liked} onSave={()=>setLiked(toggleLike(entry))} onConsult={({option})=>setAction(visit||item.doctor?"비대면진료":label==="약국"?"약국 문의":"병원상담",option)}/>;
 }
 return <div className="listing-page">
 <div className="listing-heading"><div>{(group||item)&&<small>의료·건강 {group&&" / "+name}</small>}<h1>{item?({service:"서비스",clinic:"병원",doctor:"의료진"})[type]+" 상세":topic?topic+" 비대면진료":group?name:"의료·건강"}</h1></div>
 {(group||item||cost)&&<button onClick={()=>go("/category/medical")}>전체 분야</button>}</div>
 {!item&&<>
 {!group&&!topic&&!cost&&<section className="home-categories"><div className="categories-grid" style={{gridTemplateColumns:"repeat(auto-fit,minmax(62px,1fr))"}}>{groups.map(([g,Icon])=>
 <button key={g} onClick={()=>chooseGroup(g)}><span className="source-category-icon">{typeof Icon==="string"?<img alt="" src={icons[Icon]}/>:<Icon size={21}/>}</span>{g}</button>)}</div></section>}
 {!topic&&name==="탈모"&&<div style={{padding:"0 16px"}}><Choices labels={["전체",...hair]} value={sub||"전체"} select={v=>change({sub:v==="전체"?null:v,tab:tabs[0],cost:v===hair[3]?"약 가격":null})}/></div>}
 <section className="home-section" style={{paddingBlock:12}}>
 <Choices labels={tabs} value={cost?"":tab} select={v=>change({tab:v,sub:sub===hair[3]?null:sub})}/>
 <div className="section-heading" style={{marginBottom:0}}><h2>가격 비교</h2></div>{priceButtons}
 </section></>}
 {!topic&&name!=="약국"&&<div style={{padding:"0 16px"}}><Choices labels={actions} select={setAction}/></div>}
 {cost?<Section title={cost+" 비교"}>
 <small>저장 당시 가격이며 원화와 달러는 따로 정렬됩니다. 단위·용량·횟수가 같은 항목끼리 비교해 주세요.</small>
 {lookup}
 {prices.map((p,i)=><Field key={i} name={p.title} value={<>{p.info} <button className="demo-link" onClick={()=>go("/care/medical-cost?topic="+encodeURIComponent(p.link.replace("https://my-doctor.io","")))}>가격표 보기</button></>}/>)}
 {options.slice(0,limit).map(({x,title,value,i})=><Row key={x.id+"-"+i} title={title+" · "+value} info={x.name+" · "+(byClinic.get(x.clinic)?.name||"")} onClick={()=>open("service",x)}/>)}
 {!prices.length&&!options.length&&<Row title="해당 조건의 가격 자료가 없습니다" info={"전체 "+cost+" 보기"} onClick={()=>go("/medical?cost="+encodeURIComponent(cost))}/>}
 {options.length>limit&&<Row title="더 보기" onClick={()=>more(limit+24)}/>}
 </Section>:<Section title={(name==="약국"&&tab==="병원"?"약국":tab)+" "+rows.length}>
 {lookup}
 {reviews&&<p>저장된 평점과 후기 수입니다. 개별 후기 본문은 제공되지 않습니다.</p>}
 {rows.slice(0,limit).map(x=>row(x.options?"service":byDoctor.get(x.id)===x?"doctor":"clinic",x,reviews?review(x):null))}
 {!rows.length&&<Row title="일치하는 저장 자료가 없습니다" info={"전체 "+tab+" 보기"} onClick={()=>go("/medical?tab="+encodeURIComponent(tab))}/>}
 {rows.length>limit&&<Row title="더 보기" onClick={()=>more(limit+24)}/>}
 </Section>}
 </div>;
}

import React,{useState} from "react";
import {ChevronRight,Stethoscope,Eye,Baby,Pill,ClipboardList,Sparkles} from "lucide-react";
import {aiRoute} from "../lib/platformContext";

// The same category, list, detail and price controls use source-specific fields.
const groups=[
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
const empty="저장된 정보가 없습니다. 원문에서 확인해 주세요.";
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
const external=(href,label)=><a href={href} target="_blank" rel="noreferrer">{label} ↗</a>;
export function MedicalScreen({data:{medical:{services,clinics,providers,pricing},icons},params,go}){
 const [limit,more]=useState(12),[q,search]=useState("");
 const get=k=>params.get(k)||"";
 const group=groups.find(g=>g[0]===get("group")),name=group?.[0]||"전체";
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
 const change=patch=>go(route({type:null,id:null,cost:null,...patch}));
 const open=(kind,x)=>go(x.original||route({type:kind,id:x.id}));
 const relevant=x=>!lens||lens.test([x.name,x.tags,x.options?null:x.info].join(" "));
 const hits=x=>[x.name,x.info,x.tags,byClinic.get(x.clinic)?.name].join(" ").toLowerCase().includes(q.trim().toLowerCase());
 const selectedServices=services.filter(relevant);
 const linked=x=>type==="clinic"?x.clinic===item.id:type==="doctor"?x.doctor===item.id:false;
 const row=(kind,x,info)=><Row key={kind+x.id} title={x.name} info={info||[byClinic.get(x.clinic)?.name,money(x),review(x)||(!x.doctor&&x.info)].filter(Boolean).join(" · ")} image={x.image} onClick={()=>open(kind,x)}/>;
 const chooseGroup=g=>go("/medical?"+new URLSearchParams({group:g,tab:g==="약국"?"병원":g==="검진"?"가격 비교":tabs[0],...(g==="검진"?{cost:"검사비"}:{})}));
 const listKind=tab==="병원"?"clinic":tab==="의료진"?"doctor":"service";
 const reviews=tab==="치료 후기";
 const rows=(reviews?[...services,...providers,...clinics].filter(x=>review(x)):buckets[listKind]).filter(x=>relevant(x)&&hits(x));
 const subject=item?.name||[name,sub].filter(Boolean).join(" · ");
 const target=type==="doctor"?item:byDoctor.get(item?.doctor);
 const clinic=type==="clinic"?item:byClinic.get(item?.clinic);
 const related=item?services.filter(linked):[];
 const doctors=item?providers.filter(linked):[];
 const setAction=intent=>go(aiRoute({category:"medical",service:subject,serviceId:item?.id,provider:clinic?.name,providerId:clinic?.id,expert:target?.name,expertId:target?.id,price:item&&money(item),intent,source:route({})}));
 const prices=pricing.filter(p=>p.kind===cost&&(relevant({name:p.title})||name==="약국"&&cost==="약 가격")&&hits({name:p.title}));
 const options=selectedServices.filter(x=>hits(x)&&(x.doctor?"진료비":"시술비")===cost)
   .flatMap(x=>x.options.map(([title,value],i)=>({x,title,value,i})))
   .sort((a,b)=>a.value.startsWith("$")-b.value.startsWith("$")||Number(a.value.replace(/\D/g,""))-Number(b.value.replace(/\D/g,"")));
 const lookup=<form className="listing-search" onSubmit={e=>e.preventDefault()}><input aria-label="결과 검색" placeholder="이름이나 항목으로 검색" value={q} onChange={e=>{search(e.target.value);more(12)}}/>{q&&<button type="button" onClick={()=>search("")}>지우기</button>}</form>;
 const priceButtons=<Choices labels={costs} value={cost} select={v=>change({cost:v,tab:"가격 비교"})}/>;
 return <div className="listing-page">
 <div className="listing-heading"><div>{(group||item)&&<small>의료·건강 {group&&" / "+name}</small>}<h1>{item?({service:"서비스",clinic:"병원",doctor:"의료진"})[type]+" 상세":group?name:"의료·건강"}</h1></div>
 {(group||item||cost)&&<button onClick={()=>go("/category/medical")}>전체 분야</button>}</div>
 {!item&&<>
 {!group&&<section className="home-categories"><div className="categories-grid" style={{gridTemplateColumns:"repeat(auto-fit,minmax(62px,1fr))"}}>{groups.map(([g,Icon])=>
 <button key={g} onClick={()=>chooseGroup(g)}><span className="source-category-icon">{typeof Icon==="string"?<img alt="" src={icons[Icon]}/>:<Icon size={21}/>}</span>{g}</button>)}</div></section>}
 {name==="탈모"&&<div style={{padding:"0 16px"}}><Choices labels={["전체",...hair]} value={sub||"전체"} select={v=>change({sub:v==="전체"?null:v,tab:tabs[0],cost:v===hair[3]?"약 가격":null})}/></div>}
 <section className="home-section" style={{paddingBlock:12}}>
 <Choices labels={tabs} value={cost?"":tab} select={v=>change({tab:v,sub:sub===hair[3]?null:sub})}/>
 <div className="section-heading" style={{marginBottom:0}}><h2>가격 비교</h2></div>{priceButtons}
 </section></>}
 <div style={{padding:"0 16px"}}><Choices labels={actions} select={setAction}/></div>
 {item?<Section title={item.name}>
 {item.image&&<img src={item.image} alt={item.name} style={{width:"100%",maxHeight:330,objectFit:"contain"}}/>}
 {type==="service"&&<>
 <Field name="시술 및 진료 설명" value={item.info||item.options.map(o=>o[0]).join(" · ")||item.name}/>
 {clinic&&row("clinic",clinic)}{target&&row("doctor",target)}
 <Field name="전후사진" value={item.doctor?"비대면진료 항목":external(item.link,"원문에서 전후사진 제공 여부 확인")}/>
 <Field name="치료 및 시술비용" value={item.options.length?item.options.map(([label,v],i)=><div key={i}>{label} · <b>{v}</b></div>):null}/>
 <Field name="추가비용" value={item.fees?.map(f=>(fees[f.label]||f.label)+" "+(fees[f.value]||f.value)).join(" · ")}/>
 <Field name="소요시간 및 주의사항" value={<>{item.duration&&"소요시간 "+item.duration+"분 · "}{item.notes&&"회복기간 "+item.notes+"일 · "}{external(item.link,"주의사항 원문 확인")}</>}/>
 </>}
 {type==="clinic"&&<>
 <Field name="병원정보" value={item.info||item.name}/>
 <Field name="의료진" value={doctors.length?doctors.map(x=>row("doctor",x)):null}/>
 <Field name="가격" value={related.filter(money).map(s=>s.name+" "+money(s)).join(" · ")}/>
 <Field name="이벤트" value={related.some(s=>!s.doctor)?related.filter(s=>!s.doctor).map(x=>row("service",x)):null}/>
 </>}
 {type==="doctor"&&<>
 {clinic&&row("clinic",clinic)}
 <Field name="전문분야" value={item.specialty||(item.tags.length?"등록 진료 항목 · "+item.tags.join(", "):null)}/>
 <Field name="경력" value={external(item.link,"의료진 약력 확인")}/>
 <Field name="진료시간" value={external(item.link,"현재 진료시간 확인")}/>
 </>}
 {related.filter(x=>x.doctor).map(x=>row("service",x))}
 <Field name="치료 후기" value={<>{review(item)||review(target||{})} {external(item.link,"원문에서 후기 확인")}</>}/>
 {item.link?.startsWith("https://my-doctor.io/")&&<Row title="기존 상세 화면 열기" onClick={()=>go("/care/detail?target="+encodeURIComponent(item.link.slice("https://my-doctor.io".length)))}/>}
 {item.original&&<Row title="사진과 원본 상세 보기" onClick={()=>go(item.original)}/>}
 <p>{external(item.link,"출처에서 최신 정보 확인")}</p>
 <h3>가격 비교</h3>{priceButtons}
 <Choices labels={actions} select={setAction}/>
 </Section>:cost?<Section title={cost+" 비교"}>
 <small>저장 당시 가격이며 원화와 달러는 따로 정렬됩니다. 단위·용량·횟수가 같은 항목끼리 비교해 주세요.</small>
 {lookup}
 {prices.map((p,i)=><Field key={i} name={p.title} value={<>{p.info} {external(p.link,"출처")}</>}/>)}
 {options.slice(0,limit).map(({x,title,value,i})=><Row key={x.id+"-"+i} title={title+" · "+value} info={x.name+" · "+(byClinic.get(x.clinic)?.name||"")} onClick={()=>open("service",x)}/>)}
 {!prices.length&&!options.length&&<Row title="해당 조건의 가격 자료가 없습니다" info={"전체 "+cost+" 보기"} onClick={()=>go("/medical?cost="+encodeURIComponent(cost))}/>}
 {options.length>limit&&<Row title="더 보기" onClick={()=>more(limit+24)}/>}
 </Section>:<Section title={(name==="약국"&&tab==="병원"?"약국":tab)+" "+rows.length}>
 {lookup}
 {reviews&&<p>저장된 평점과 후기 수입니다. 상세에서 원문을 확인하실 수 있습니다.</p>}
 {rows.slice(0,limit).map(x=>row(x.options?"service":byDoctor.get(x.id)===x?"doctor":"clinic",x,reviews?review(x):null))}
 {!rows.length&&<Row title="일치하는 저장 자료가 없습니다" info={"전체 "+tab+" 보기"} onClick={()=>go("/medical?tab="+encodeURIComponent(tab))}/>}
 {rows.length>limit&&<Row title="더 보기" onClick={()=>more(limit+24)}/>}
 </Section>}
 </div>;
}

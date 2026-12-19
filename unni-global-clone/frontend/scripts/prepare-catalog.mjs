// Reuse the published UNNI snapshot and public MyDoctor observations only.
// No API credentials, inquiries or user records are needed.
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {existsSync,mkdirSync,mkdtempSync,readFileSync,writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {resolve} from "node:path";

const checkedOut=resolve("../..");
let repository=checkedOut;
if(!existsSync(resolve(checkedOut,".git"))){
  repository=mkdtempSync(resolve(tmpdir(),"hitel-public-catalog-"));
  execFileSync("git",["clone","--bare","--filter=blob:none","https://github.com/lyonbegin/korea-prebook-miniapps.git",repository],{stdio:"inherit"});
}
const git=(...args)=>execFileSync("git",["-C",repository,...args],{maxBuffer:128*1024*1024});
function source(branch,override){
  if(override)return override;
  const ref="refs/remotes/origin/"+branch;
  try{git("rev-parse","--verify",ref);}
  catch{git("fetch","--depth=1","origin","refs/heads/"+branch+":"+ref);}
  return ref;
}
const dir="public/snapshot/";
mkdirSync(dir,{recursive:true});
if(!existsSync(dir+"database.json")||!existsSync(dir+"catalog.json")){
  const pages=source("gh-pages",process.env.UNNI_PAGES_REF);
  const archive=git("archive",pages,"unni/snapshot");
  execFileSync("tar",["-xf","-","--strip-components=2","-C",dir],{input:archive});
}
const md=source("feature/mydoctor-hermes-to-react-web-20261114",process.env.MYDOCTOR_REF);
const doctorFile=name=>JSON.parse(git("show",md+":mydoctor-clone/frontend/src/data/"+name+".json"));
const raw=readFileSync(dir+"database.json");
const manifest=JSON.parse(readFileSync(dir+"database-manifest.json"));
if(createHash("sha256").update(raw).digest("hex")!==manifest.sha256) throw Error("UNNI snapshot checksum mismatch");
const {tables}=JSON.parse(raw);
const c=JSON.parse(readFileSync(dir+"catalog.json"));
const hash=s=>createHash("sha256").update(s).digest("hex").slice(0,20);
function include(bucket,id,title,summary,extra={}){
  const path="/"+bucket+"/"+id;
  if(c.items[path])return;
  const item={id,path,type:bucket==="contents"?"article":bucket.slice(0,-1),title:title||id,summary,
    sourceHref:"/us"+path,...extra};
  c.items[path]=item;
  (c[bucket==="contents"?"articles":bucket]??=[]).push(item);
}
for(const h of tables.hospitals)include("hospitals",h.original_hospital_id,h.name,[h.city,h.address].filter(Boolean).join(" · "),{rating:h.public_rating,reviewCount:h.public_review_count});
for(const e of tables.events)include("events",e.original_event_id,e.public_title,"",{
  price:e.min_price==null?"":e.currency+" "+e.min_price,rating:e.public_rating,reviewCount:e.public_review_count});
for(const a of tables.article_refs)include("contents",a.original_article_id,a.public_title,"");
const links=new Map();
for(const {category_id,original_event_id} of tables.event_categories){
  const path="/events/"+original_event_id;
  if(!c.items[path])continue;
  if(!links.has(category_id))links.set(category_id,new Set(c.categories[category_id]));
  links.get(category_id).add(path);
}
for(const cat of tables.categories){
  const ids=links.get(cat.category_id);
  if(ids)c.categoryNames[cat.name_en]=c.categories[cat.category_id]=[...ids];
}
// Keep source IDs distinct. A name alone is not enough to merge two clinics.
const observed=doctorFile("department-hospitals-observed");
const seen=new Map();
for(const [dept,regions] of Object.entries(observed.departments)){
  for(const {rows,source_url} of Object.values(regions)){
    for(const h of rows){
      const key=h.name+"|"+h.address;
      if(!seen.has(key))seen.set(key,{h,source_url,depts:new Set()});
      seen.get(key).depts.add(dept);
    }
  }
}
for(const [key,{h,source_url,depts}] of seen){
  const summary=[...depts,h.address,h.station,h.hours,observed.observed_at].filter(Boolean).join(" · ");
  include("hospitals","md-"+hash(key),h.name,summary,{external:source_url});
}
const pages=[...doctorFile("verified-public-page-facts-29"),...doctorFile("verified-public-menu-facts-72")];
for(const page of pages){
  for(const link of page.links){
    const hospital=link.path.match(/^\/hospital\/detail\?hospital_id=(\d+)$/);
    const provider=link.path.match(/^\/telemedicine\/doctor\/[^/]+-(\d+)$/);
    if(!hospital&&!provider)continue;
    const id=hospital?"mdh-"+hospital[1]:"mdt-"+provider[1];
    const title=link.label.split(/ 의사 | 병원 상세 보기| 야간 진료| 일요일 진료| 토요일 진료/)[0];
    include("hospitals",id,title,provider?"비대면진료 의료진":"병원 정보",{external:"https://my-doctor.io"+link.path});
  }
  for(const p of page.pharmacy_cards||[]){
    include("hospitals","mdp-"+hash(p.name+"|"+p.address),p.name,"약국 · "+p.address,{external:"https://my-doctor.io"+page.path});
  }
}
c.home.departments=Object.keys(observed.departments);
c.home.clinicCount=c.hospitals.length;
c.home.eventCount=c.events.length;
// Restore the original DB identities; never infer a doctor from the clinic name.
const attributes=value=>typeof value==="string"?JSON.parse(value):value||{};
const idsByCategory=new Map(tables.categories.map(row=>[row.category_id,row.name_en]));
const categoryByEvent=new Map();
for(const row of tables.event_categories){
  const list=categoryByEvent.get(row.original_event_id)||[];
  list.push(idsByCategory.get(row.category_id));
  categoryByEvent.set(row.original_event_id,list);
}
const facts={events:{},hospitals:{},doctors:{}};
for(const row of tables.hospitals)facts.hospitals[row.original_hospital_id]={...row,attributes:attributes(row.attributes),doctors:[]};
for(const row of tables.events)facts.events[row.original_event_id]={...row,public_attributes:attributes(row.public_attributes),options:[]};
for(const row of tables.event_options)facts.events[row.original_event_id]?.options.push({...row,public_attributes:attributes(row.public_attributes)});
for(const row of tables.doctors){
 const a=attributes(row.public_attributes),id=row.original_doctor_id;
 const fact={...row,public_attributes:a};
 facts.doctors[id]=fact;
 facts.hospitals[row.original_hospital_id]?.doctors.push(fact);
 include("doctors",id,row.display_name,[a.jobTitle,a.medicalSpecialty,facts.hospitals[row.original_hospital_id]?.name].filter(Boolean).join(" · "),{rating:a.rating,reviewCount:a.reviewCount});
}
c.doctors=Object.values(c.items).filter(x=>x.path.startsWith("/doctors/"));
c.taxonomy=tables.categories;
for(const item of c.events){
 const fact=facts.events[item.id];
 if(!fact)continue;
 const prices=fact.options.map(x=>x.public_attributes.localKRW).filter(n=>n!=null&&Number.isFinite(Number(n)));
 const clinic=facts.hospitals[fact.original_hospital_id];
 const fields={categories:categoryByEvent.get(item.id)||[],price:item.price||(prices.length?Math.min(...prices).toLocaleString("ko-KR")+"원~":""),summary:item.summary||clinic?.name||"",rating:item.rating||fact.public_rating,reviewCount:item.reviewCount||fact.public_review_count};
 Object.assign(item,fields);
 Object.assign(c.items[item.path.split("?")[0]]??={...item},fields);
}
for(const section of c.home.homeSections)for(const card of section.events||[]){
 const saved=c.items[card.path];
 if(saved)for(const k of ["price","summary","rating","reviewCount"])card[k] ||= saved[k];
}
for(const [key,item] of Object.entries(c.items)){
 if(item.type==="doctor"&&facts.doctors[item.id])item.summary ||= facts.doctors[item.id].public_attributes.medicalSpecialty;
}
writeFileSync(dir+"facts.json",JSON.stringify(facts));
writeFileSync(dir+"integrated.json",JSON.stringify(c));
console.log("Saved records (not unique physical locations)",{clinics:c.hospitals.length,events:c.events.length,articles:c.articles.length,
  departments:seen.size,linkedHospitals:c.hospitals.filter(h=>h.id.startsWith("mdh-")).length,
  telemedicine:c.hospitals.filter(h=>h.id.startsWith("mdt-")).length,pharmacies:c.hospitals.filter(h=>h.id.startsWith("mdp-")).length});


const services=[],providers=new Map(),clinics=new Map(),pricing=[];
const clinic=(id,name,extra={})=>{
  if(!clinics.has(id))clinics.set(id,{id,name,tags:[],...extra});
  return clinics.get(id);
};
for(const h of c.hospitals){
  if(h.id.startsWith("mdt-"))continue;
  clinic(h.id,h.title,{info:h.summary,image:h.image,link:h.external||"https://unni.app"+h.sourceHref,
    original:c.details[h.path]?h.path:null,reviews:h.reviewCount});
}
for(const e of c.events){
  const file=c.details[e.path.split("?")[0]];
  const d=file?JSON.parse(readFileSync(dir+file)).detail:null;
  const [station,label]=e.summary?.split(e.title)[0]?.split("・")||[];
  const matches=label?c.hospitals.filter(h=>h.title===label):[];
  const stored=facts.hospitals[facts.events[e.id]?.original_hospital_id];
  const h=d?.clinic||(stored?{id:stored.original_hospital_id,name:stored.name,path:"/hospitals/"+stored.original_hospital_id}:null)||(matches.length===1?{id:matches[0].id,name:label}:null);
  const tags=e.title;
  if(h?.id)clinic(String(h.id),h.name,{link:"https://unni.app/us"+h.path,info:h.station}).tags.push(tags);
  const options=(d?.options||[]).map(o=>[o.title,o.prices?.localPrice||o.prices?.salePrice]).filter(o=>o[1]);
  if(!options.length&&e.price)options.push([e.title,e.price]);
  services.push({id:e.id,name:e.title,tags,clinic:h?.id?String(h.id):null,image:e.image,options,
    original:e.path,link:"https://unni.app"+e.sourceHref,
    reviews:d?.stats?.reviews||e.reviewCount,rating:d?.stats?.rating||e.rating,
    fees:d?.infoRows?.filter(x=>x.value)||(e.summary?.includes("VAT included")?[{label:"VAT",value:"Included"}]:[]),duration:d?.duration,notes:d?.downtime,info:d?.sections?.about?.text||(label?[station,label,e.title].join(" · "):e.summary)});
}
for(const p of pages){
  const topic=p.path.split("/")[2]?.split("-비대면")[0]||"";
  for(const l of p.links){
    const hid=l.path.match(/^\/hospital\/detail\?hospital_id=(\d+)$/)?.[1];
    if(hid&&p.path.startsWith("/medical-cost/"))clinics.get("mdh-"+hid)?.tags.push(topic);
    const match=decodeURIComponent(l.path).match(/^\/telemedicine\/doctor\/(.+)-([^-]+)-(\d+)$/);
    if(!match)continue;
    const [,hospital,name,id]=match;
    const link="https://my-doctor.io"+l.path;
    const h=clinic("provider-"+id,hospital,{link,info:"비대면진료 의료진 소속 기관"});
    if(!providers.has(id))providers.set(id,{id,name,clinic:h.id,tags:[],link});
    const doc=providers.get(id);
    if(!p.path.includes("비대면진료"))continue;
    doc.tags.push(topic);h.tags.push(topic);
    doc.specialty ||= l.label.match(/([가-힣]+ 전문의)/)?.[1];
    doc.reviews ||= l.label.match(/리뷰 ([\d,+]+)/)?.[1];
    doc.rating ||= l.label.match(/\d+%/)?.[0];
    const fee=l.label.match(/([^ ]+ 처방 \([^)]+\)) ([\d,]+원)/);
    services.push({id:"visit-"+id+"-"+topic,name:topic+" 비대면진료 · "+name,tags:topic,doctor:id,clinic:h.id,
      info:hospital+" · "+name+" 의사",link,options:fee?[[fee[1],fee[2]]]:[]});
  }
  if(!p.path.startsWith("/medical-cost/"))continue;
  const link="https://my-doctor.io"+p.path;
  if(topic==="MRI검사")for(const row of p.tables[0].rows)pricing.push({kind:"검사비",title:row[0],info:"최저 "+row[1]+" · 평균 "+row[2]+" · 최고 "+row[3],link});
  if(topic==="모발-이식")pricing.push({kind:"시술비",title:"모발이식 · 1모 기준",info:p.title,link});
  if(!/탈모약|여드름약|다이어트약|마운자로|위고비|삭센다/.test(topic))continue;
  p.tables.forEach(({headers,rows},i)=>{
    if(!headers.length||!rows.length)return;
    headers.slice(1).forEach((unit,j)=>pricing.push({kind:i?"약 가격":"진료비",title:p.path.split("/").pop()+" · "+unit,
      info:rows.map(r=>r[0].replace("나만의닥터 ","")+" "+r[j+1]).join(" · "),link}));
  });
}
for(const x of c.doctors){
 const f=facts.doctors[x.id];
 if(!f)continue;
 const h=clinics.get(f.original_hospital_id);
 const record={id:"unni-"+x.id,original:x.path,name:x.title,clinic:h?.id,tags:h?.tags||[],info:x.summary,specialty:f.public_attributes.medicalSpecialty,link:f.source_url,rating:x.rating,reviews:x.reviewCount};
 providers.set(record.id,record);
}
const uniqueServices=[...new Map(services.map(x=>[x.id,x])).values()];
console.log("Medical source relations",uniqueServices.length,clinics.size,providers.size,pricing.length);
const topics=pages.filter(p=>/^\/(medical-cost|medicine|healthLab)\//.test(p.path))
 .map(({path,title,headline,tables,links})=>({path,title,headline,tables,links:links.filter(l=>/^\/(hospital\/detail|medicine\/|healthLab\/|medical-cost\/)/.test(l.path))}));
writeFileSync(dir+"medical.json",JSON.stringify({topics,services:uniqueServices,clinics:[...clinics.values()],providers:[...providers.values()],pricing}));


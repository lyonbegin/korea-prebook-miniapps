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
    include("hospitals",id,title,provider?"비대면진료 · 의료진 원문 확인":"병원 정보 · 원문 확인",{external:"https://my-doctor.io"+link.path});
  }
  for(const p of page.pharmacy_cards||[]){
    include("hospitals","mdp-"+hash(p.name+"|"+p.address),p.name,"약국 · "+p.address,{external:"https://my-doctor.io"+page.path});
  }
}
c.home.departments=Object.keys(observed.departments);
c.home.clinicCount=c.hospitals.length;
c.home.eventCount=c.events.length;
writeFileSync(dir+"integrated.json",JSON.stringify(c));
console.log("Saved records (not unique physical locations)",{clinics:c.hospitals.length,events:c.events.length,articles:c.articles.length,
  departments:seen.size,linkedHospitals:c.hospitals.filter(h=>h.id.startsWith("mdh-")).length,
  telemedicine:c.hospitals.filter(h=>h.id.startsWith("mdt-")).length,pharmacies:c.hospitals.filter(h=>h.id.startsWith("mdp-")).length});

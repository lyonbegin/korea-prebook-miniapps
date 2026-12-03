import fs from "node:fs/promises";
import path from "node:path";
import crypto from "node:crypto";
import {chromium} from "playwright";
const origin="https://unni.app",migration=(process.env.UNNI_MIGRATION_GATEWAY||"").replace(/\/$/,""),out=path.resolve(process.env.SNAPSHOT_OUT||"public/snapshot");
const browser=await chromium.launch({headless:true,args:["--no-sandbox"]});
const ctx=await browser.newContext({locale:"en-US",userAgent:"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"});
const page=await ctx.newPage();
const cat={Lifting:419,Skin:411,Botox:415,Filler:416,Rhinoplasty:412,Eye:413,"Face Contour":414,Breast:421,Body:422,Hair:418,"Hair Removal":537,"K-Med":417,Dental:420,Others:423};
const bare=p=>String(p||"").split("?")[0];
const seen=new Map(),details={},categories={},categoryNames={},districtNames={};
const unique=(arr)=>[...new Map(arr.filter(x=>x?.path).map(x=>[bare(x.path),x])).values()];
function collect(d){for(const k of ["events","hospitals","doctors","articles"]){for(const item of d[k]||[]){const key=bare(item.path);if(!seen.has(key))seen.set(key,item);}}for(const s of d.homeSections||[])for(const item of s.events||[]){const key=bare(item.path);if(!seen.has(key))seen.set(key,item);}}
async function load(route){
 const src=route==="/"?"/us":"/us"+route;
 const r=await ctx.request.get((migration?migration+"/gateway/public-web":origin)+src,{headers:{Accept:"text/html","Accept-Language":"en"},timeout:18000,maxRedirects:3});
 if(!r.ok())throw Error("HTTP "+r.status()+" "+route);
 const html=await r.text();await r.dispose();
 const data=await page.evaluate(async({html,route})=>{const mod=await import("/src/lib/sourceModel.js");return mod.parseSource(html,route)},{html,route});
 if(!data||!data.pageTitle)throw Error("Invalid source "+route);
 return data;
}
async function pool(arr,n,fn){let i=0;await Promise.all(Array.from({length:n},async()=>{while(i<arr.length){const x=arr[i++];try{await fn(x)}catch(e){console.log("SKIP",String(x),String(e.message).slice(0,180))}}}));}
const media=new Map();
const urlPattern=/^https:\/\/(image2\.gnsister\.com|unni\.app|env\.gnsister\.com)\//i;
function gather(x,key=""){if(typeof x==="string"){if(urlPattern.test(x)&&(/^(image|src|url|banner|images)$/.test(key)||/^https:\/\/image2\.gnsister\.com\//i.test(x)||/\.(webp|png|jpe?g|gif|avif)(\?|$)/i.test(x)))media.set(x,null);return;}if(Array.isArray(x)){x.forEach(v=>gather(v,key));return;}if(x&&typeof x==="object")for(const [k,v] of Object.entries(x))gather(v,k);}
function rewrite(x,key=""){if(typeof x==="string"){if(media.has(x))return media.get(x)||"";if(/^https?:\/\//i.test(x)&&["image","src","url","banner"].includes(key))return "";return x;}if(Array.isArray(x))return x.map(v=>rewrite(v,key));if(x&&typeof x==="object")return Object.fromEntries(Object.entries(x).map(([k,v])=>[k,rewrite(v,k)]));return x;}
try{
 await page.goto("http://127.0.0.1:5173/",{waitUntil:"domcontentloaded"});
 await fs.mkdir(path.join(out,"details"),{recursive:true});await fs.mkdir(path.join(out,"media"),{recursive:true});
 const [home,events,hospitals,articles,district]=await Promise.all(["/","/events","/hospitals","/contents","/district-filter?returnToHome=true"].map(load));
 if(!(home.homeSections||[]).some(s=>s.events?.length)||!events.events?.length||!hospitals.hospitals?.length||!district.districtGroups?.cities?.length)throw Error("Required real public data missing; do not publish");
 [home,events,hospitals,articles,district].forEach(collect);
 for(const reg of district.districtGroups?.regions||[]){if(reg.code)districtNames[reg.code]=reg.name;for(const x of reg.items||[])if(x.id)districtNames[x.id]=x.name;}
 await pool(Object.entries(cat),4,async([name,id])=>{const d=await load("/events?q="+encodeURIComponent(name)+"&categoryId="+id);collect(d);const ids=unique(d.events||[]).map(x=>bare(x.path));if(ids.length){categories[id]=ids;categoryNames[name]=ids;}});
 const base=[...seen.values()];
 // Detailed records are captured separately; an uncaptured item still has an honest factual listing detail.
 const limits={event:160,hospital:45,doctor:25,article:15};
 let todo=[];for(const [kind,limit] of Object.entries(limits))todo.push(...base.filter(x=>x.type===kind).slice(0,limit));
 const captured=new Map();
 const priceHistory={};
 await pool(todo,6,async item=>{const k=bare(item.path);const data=await load(k);if(!data.detailKind||!data.detail||!data.pageTitle)throw Error("No verified detail");captured.set(k,data);collect(data);});
 const extra=[...seen.values()].filter(x=>x.type==="doctor"&&!captured.has(bare(x.path))).slice(0,25);
 await pool(extra,5,async item=>{const k=bare(item.path);const d=await load(k);if(d.detailKind&&d.detail)captured.set(k,d);});
 if(migration)await pool([...captured.values()].filter(x=>x.detailKind==="events").map(x=>x.id),6,async id=>{const r=await ctx.request.get(migration+"/catalog/events/"+id+"/price-history",{timeout:8000});if(r.ok()){const v=await r.json();if(v.price_changes?.length)priceHistory[id]=v.price_changes;}await r.dispose();});
 const all=[...seen.values()];
 const model={observedAt:new Date().toISOString(),home,district,events:unique(all.filter(x=>x.type==="event")),hospitals:unique(all.filter(x=>x.type==="hospital")),articles:unique(all.filter(x=>x.type==="article")),items:Object.fromEntries(seen),categories,categoryNames,districtNames,details,priceHistory};
 // Public source image references: copy only supported image MIME types and public, cacheable responses.
 gather(model);for(const data of captured.values())gather(data);
 const imageJobs=[...media.keys()].slice(0,650);
 await pool(imageJobs,8,async url=>{
   const r=await ctx.request.get(url,{timeout:12000,maxRedirects:0});if(!r.ok())return;
   const h=r.headers(),mime=(h["content-type"]||"").split(";")[0],cc=h["cache-control"]||"";
   if(/no-store|private/i.test(cc)||h["set-cookie"]||!["image/webp","image/png","image/jpeg","image/avif","image/gif"].includes(mime))return;
   const b=await r.body();await r.dispose();if(!b.length||b.length>3*1024*1024)return;
   const name=crypto.createHash("sha256").update(url).digest("hex").slice(0,28)+"."+({"image/jpeg":"jpg","image/webp":"webp","image/png":"png","image/avif":"avif","image/gif":"gif"}[mime]);
   await fs.writeFile(path.join(out,"media",name),b);media.set(url,"/korea-prebook-miniapps/unni/snapshot/media/"+name);
 });
 for(const [k,data] of captured){const file="details/"+k.slice(1).replaceAll("/","-")+".json";details[k]=file;await fs.writeFile(path.join(out,file),JSON.stringify(rewrite(data)));}
 await fs.writeFile(path.join(out,"catalog.json"),JSON.stringify(rewrite(model)));
 console.log("SNAPSHOT_COUNTS",JSON.stringify({observedAt:model.observedAt,events:model.events.length,hospitals:model.hospitals.length,articles:model.articles.length,details:captured.size,categories:Object.keys(categories).length,localMedia:[...media.values()].filter(Boolean).length,mediaCandidates:media.size,priceHistoryEvents:Object.keys(priceHistory).length}));
}finally{await browser.close()}

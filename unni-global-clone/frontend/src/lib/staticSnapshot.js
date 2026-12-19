const root=import.meta.env.BASE_URL+"snapshot/";
export const snapshotAsset=name=>root+"media/"+name;
export async function readPriceHistory(id){const c=await catalog();return c.priceHistory?.[id]||[];}
let pending,medical,facts;
export const medicalIndex=()=>medical??=json("medical.json").catch(e=>{medical=null;throw e});
export const publicFacts=()=>facts??=json("facts.json").catch(e=>{facts=null;throw e});
async function json(file){const r=await fetch(root+file,{credentials:"omit"});if(!r.ok)throw Error("Saved catalog unavailable ("+r.status+")");const text=await r.text();
 // The stored media paths are relative to the shared GitHub Pages site.
 return JSON.parse(text.replaceAll("/korea-prebook-miniapps/unni/snapshot/media/",root+"media/"));}
const catalog=()=>pending||(pending=json("integrated.json").catch(e=>{pending=null;throw e}));
const norm=s=>String(s||"").toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim();
const bare=p=>String(p||"").split("?")[0];
function matches(item,q){const words=norm(q).split(" ").filter(Boolean);const hay=norm([item.title,item.summary,item.categories?.join(" ")].join(" "));return words.every(w=>hay.includes(w));}
export async function loadSnapshotRoute(route){
 const c=await catalog(),path=bare(route),p=new URLSearchParams(route.split("?")[1]||"");
 if(path==="/medical"||path.startsWith("/care/"))return {medical:await medicalIndex(),icons:c.home.homeCategoryIcons};
 if(path==="/category/medical"||path==="/medical-home")return {...c.home,articles:c.articles,taxonomy:c.taxonomy,snapshotAt:c.observedAt};
 if(path==="/"||path==="/platform/search"||path.startsWith("/category/"))return {...c.home,events:c.events,hospitals:c.hospitals,doctors:c.doctors||[],articles:c.articles,snapshotAt:c.observedAt};
 if(path==="/district-filter")return {...c.district,snapshotAt:c.observedAt};
 if(/^\/(events|hospitals|doctors|contents)\/[^/]+$/.test(path)){
   const file=c.details[path];
   if(file){
     const data=await json(file);
     const opts=data.detail?.options||[];
     const uuid=p.get("optionId"),idx=p.get("optionIndex");
     let selected=uuid?opts.findIndex(o=>o.sourceOptionId===uuid):idx?Number(idx)-1:-1;
     if(Number.isInteger(selected)&&selected>=0&&selected<opts.length){data.detail.initialOptionIndex=selected;data.selectedOptionIndex=selected;}
     return {...data,snapshotAt:c.observedAt};
   }
   const item=c.items[path];
   if(item&&path.startsWith("/doctors/")){
     const doctor=(await publicFacts()).doctors[item.id],a=doctor?.public_attributes||{};
     const clinic=c.items["/hospitals/"+doctor?.original_hospital_id];
     return {id:item.id,pageTitle:item.title,detailKind:"doctors",snapshotAt:c.observedAt,
       detail:{stats:{reviews:a.reviewCount,rating:a.rating},media:{hero:item.image?{url:item.image}:null}},
       hospitals:clinic?[clinic]:[],sections:[{title:"Specialty",description:[a.jobTitle,a.medicalSpecialty].filter(Boolean).join(" · ")}].filter(x=>x.description)};
   }
   if(item&&/^(hospital|event)/.test(item.type)){
     const index=await medicalIndex(),doctor=String(item.id).startsWith("mdt-");
     const type=doctor?"doctor":path.startsWith("/events/")?"service":"clinic";
     const id=doctor?item.id.slice(4):String(item.id);
     if(index[{clinic:"clinics",service:"services",doctor:"providers"}[type]].some(x=>String(x.id)===id))
       return {medical:index,selection:new URLSearchParams({type,id}),icons:c.home.homeCategoryIcons};
   }
   if(item)return {pageTitle:item.title,snapshotItem:item,snapshotAt:c.observedAt};
   throw Error("This public detail has not been saved yet.");
 }
 if(path==="/community"||path==="/reviews")return {pageTitle:path==="/community"?"Community":"Reviews",events:[],hospitals:[],articles:[]};
 const query=p.get("q")||p.get("category")||"",cid=p.get("categoryId");
 const category=cid&&c.categories[cid]||c.categoryNames[query];
 const area=p.get("districtName")||p.get("district")||"";
 const districts=area.split(",").map(x=>norm(c.districtNames[x]||x)).filter(Boolean);
 const byArea=x=>!districts.length||districts.some(d=>norm(x.title+" "+x.summary).includes(d));
 const medicalMatches=path==="/search"&&query&&!districts.length?(await medicalIndex()).providers.filter(x=>matches({title:x.name,summary:[x.specialty,...(x.tags||[])].join(" ")},query)).map(x=>({title:x.name,path:x.original||"/medical?type=doctor&id="+x.id,summary:x.specialty||x.tags?.slice(0,3).join(" · "),rating:x.rating})):[]; 
 const eventItems=category?category.map(k=>c.items[k]).filter(Boolean):c.events.filter(x=>matches(x,query));
 return {pageTitle:query||"Saved public catalog",count:null,
 events:eventItems.filter(byArea),hospitals:c.hospitals.filter(x=>(!p.get("kind")||x.id.startsWith(p.get("kind")+"-"))&&matches(x,query)&&byArea(x)),articles:c.articles.filter(x=>matches(x,query)),doctors:medicalMatches,snapshotAt:c.observedAt};
}


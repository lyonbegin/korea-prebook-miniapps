import {industryRegistry,buildForm,validateDraft} from "./industry-engine.mjs";
import {resolveTemplate} from "./native-schema.mjs";
const o=x=>x&&typeof x==="object"&&!Array.isArray(x)?x:{};
const a=x=>Array.isArray(x)?x:[];
const s=x=>typeof x==="string"?x:"";
const id=x=>typeof x==="number"||typeof x==="string"?String(x):"";
export const categories=industryRegistry;
const aliases={food:/음식점|한식|식당|양식|중식|일식/,cafe:/카페|커피|베이커리/,beauty:/미용|뷰티|헤어|네일/,lodging:/숙박|호텔|펜션/,health:/병원|의원|약국|의료/,life:/주유소|생활|편의/,shopping:/쇼핑|유통|마트/,activities:/레저|체험/,attractions:/관광|여행|명소/,entertainment:/스포츠|오락/,events:/공연|전시/,nature:/자연|탐방/,space_rental:/대여/,train_ticket:/승차권/};
export function industryOf(p){if(categories.some(c=>c.key===p.industry))return p.industry;const v=[p.category,p.businessType,p.name].join(" ");return Object.keys(aliases).find(k=>aliases[k].test(v))||"others"}
function address(x){return s(x)||s(o(x).roadAddress)||s(o(x).fullRoadAddress)||s(o(x).fullAddress)||s(o(x).address)}
function category(x){return s(x)||s(o(x).category)||s(o(x).name)}
function image(x){try{const u=new URL(x);return u.protocol==="https:"&&!u.username&&!u.password?u.href:""}catch{return ""}}
export function normalizeRecord(x,kind="list"){const p=o(x),key=id(p.id??p.placeId);if(!key||!s(p.name))return null;const result={id:key,name:p.name,address:address(p.roadAddress)||address(p.fullRoadAddress)||address(p.address),category:category(p.category),businessType:s(p.businessType),industry:s(p.industry),image:image(p.imageUrl||p.thumbnailUrl||a(p.imageUrls)[0]),price:o(p.representativePrice),distance:typeof p.distance==="number"?p.distance:null,reviewCount:typeof p.visitorReviewCount==="number"?p.visitorReviewCount:null,booking:p.hasBooking===true,detail:kind==="detail",hours:typeof p.businessHours==="string"?p.businessHours:null,phone:s(p.phone),source:kind};result.industry=industryOf(result);return result}
export function mergeRecords(rows){const by=new Map();for(const r of rows.filter(Boolean)){const old=by.get(r.id);if(!old){by.set(r.id,r);continue}const next={...old};for(const [k,v] of Object.entries(r))if(v!==null&&v!==""&&!(typeof v==="object"&&Object.keys(v).length===0)&&!["detail","source","industry","booking"].includes(k))next[k]=v;next.detail=old.detail||r.detail;next.booking=old.booking||r.booking;next.source=old.source===r.source?r.source:"matched";next.industry=industryOf(next);by.set(r.id,next)}return [...by.values()]}
export function importData(text){let rows=[];let parsed;try{parsed=JSON.parse(text)}catch{parsed=text.split(/\r?\n/).filter(Boolean).map(l=>JSON.parse(l))}
if(parsed?.mode==="fixture")throw Error("테스트 데이터는 실제 업체로 가져올 수 없습니다.");
if(Array.isArray(parsed)){for(const r of parsed){if(r.event==="AJAX_BODY"&&r.status===200)rows.push(...extract(r.body));else if(!r.event&&r.data)rows.push(...extract(r));else if(!r.event)rows.push(normalizeRecord(r,r.detail===true?"detail":"list"))}}
else{for(const p of a(parsed.places))rows.push(normalizeRecord(p));for(const d of Object.values(o(parsed.details)))rows.push(normalizeRecord(d,"detail"));for(const e of a(parsed.responses))rows.push(...extract(e.response));if(parsed.data)rows.push(...extract(parsed))}
return mergeRecords(rows)}
function extract(body){const rows=[];for(const item of Array.isArray(body)?body:[body]){if(a(item?.errors).length)continue;const data=o(item?.data);for(const x of a(o(o(data.placeList).businesses).items))rows.push(normalizeRecord(x));if(data.placeDetail)rows.push(normalizeRecord(data.placeDetail,"detail"))}return rows.filter(Boolean)}
export function filterRecords(rows,query="",industry="",opts={}){const tokens=query.trim().toLowerCase().split(/\s+/).filter(Boolean);let r=rows.filter(p=>(!industry||p.industry===industry)&&tokens.every(q=>[p.name,p.category,p.address,p.businessType,categories.find(c=>c.key===p.industry)?.label].join(" ").toLowerCase().includes(q))&&(!opts.booking||p.booking));if(opts.sort==="reviews")r=[...r].sort((x,y)=>(y.reviewCount??-1)-(x.reviewCount??-1));return r}
export function formFor(p,type="STANDARD"){return buildForm(p.industry,type)}
export {validateDraft,resolveTemplate};
export const layoutFor=k=>categories.find(c=>c.key===k)?.renderer||"LIST";

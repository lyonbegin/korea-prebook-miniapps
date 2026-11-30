// Independent HITEL design: APK history labels and enum vocabulary are evidence,
// but industry-to-template and industry-to-form mappings below are HITEL proposals.
import {resourceCategories} from "./apk-registry.mjs";
import {nativeTemplates,bizItemTypes,resolveTemplate} from "./native-schema.mjs";
const f=(key,label,type,required=true)=>({key,label,type,required,origin:"hitel_design"});
const date=f("date","이용 날짜","date"),time=f("time","이용 시간","time"),people=f("people","인원","integer"),product=f("product","상품·서비스","text");
const visit=[product,date,time,people];
const entries={
 activities:["CAROUSEL_BIZITEM","체험 프로그램",[product,date,time,people,f("option","체험 옵션","text",false)]],
 attractions:["GALLERY_POI","관광·입장",[product,date,people]],
 beauty:["TWOCOL_BIZITEM","시술 예약",[f("service","시술","text"),f("staff","담당자","text",false),date,time]],
 cafe:["CAROUSEL_POI","카페 방문",visit],
 entertainment:["LIST_BIZITEM","시설·이용 예약",[f("facility","시설","text"),date,time,f("duration","이용 시간(분)","integer"),people]],
 events:["CAROUSEL_BIZITEM_POSTER","공연·전시",[product,date,f("session","회차","text"),people,f("seat","좌석","text",false)]],
 food:["LIST_POI","식당 예약",[date,time,people,f("seat","좌석 요청","text",false)]],
 health:["LIST_POI","진료 방문",[f("department","진료 분야","text"),f("staff","담당 의료진","text",false),date,time]],
 life:["TWOCOL_CUSTOM","생활 서비스",[product,date,time,f("request","요청사항","text",false)]],
 lodging:["GALLERY_POI","숙박",[f("checkIn","체크인","date"),f("checkOut","체크아웃","date"),people,f("room","객실","text")]],
 nature:["GALLERY_POI","자연·탐방",[]],
 others:["LIST_POI","기타 서비스",[product,date,time]],
 shopping:["TWOCOL_BIZITEM","상품 선택",[product,f("quantity","수량","integer")]],
 space_rental:["HERO_POI","공간 대여",[f("space","공간","text"),date,time,f("duration","이용 시간(분)","integer"),people]],
 train_ticket:["LIST_BIZITEM","승차권",[f("origin","출발역","text"),f("destination","도착역","text"),date,time,people]]
};
export const industryRegistry=resourceCategories.map(c=>{
 const [template,formLabel,fields]=entries[c.key];
 return {...c,template,formLabel,fields,mappingOrigin:"hitel_design",providerFormVerified:false,renderer:resolveTemplate(template).kind};
});
const fulfillment={
 STANDARD:[],VISIT:[],
 DELIVERY:[f("deliveryAddress","배송 주소","text"),f("quantity","수량","integer")],
 PICKUP:[f("pickupTime","수령 시간","time")],
 DRIVETHRU:[f("pickupTime","수령 시간","time")],
 DELIVERY_ROBOT:[f("deliveryPoint","수령 장소","text"),f("quantity","수량","integer")]
};
export function getIndustry(key){return industryRegistry.find(i=>i.key===key)||null}
export function buildForm(key,productType="STANDARD"){
 const industry=getIndustry(key);if(!industry||!bizItemTypes.includes(productType))throw Error("unknown industry or product type");
 // Fulfillment-specific forms replace visit fields rather than pretending all products need booking slots.
 const base=["DELIVERY","PICKUP","DRIVETHRU","DELIVERY_ROBOT"].includes(productType)?[product]:industry.fields;
 const fields=[...new Map([...base,...fulfillment[productType]].map(x=>[x.key,x])).values()];
 return {industryKey:key,productType,title:industry.formLabel,fields,origin:"hitel_design",providerFormVerified:false,canSubmit:false};
}
export function validateDraft(form,values={}){
 const errors={};
 for(const field of form.fields){
  const v=values[field.key];if(v===undefined||v===null||String(v).trim()===""){if(field.required)errors[field.key]="필수 항목";continue}
  if(field.type==="integer"&&(!/^\d+$/.test(String(v))||!Number.isSafeInteger(Number(v))||Number(v)<1))errors[field.key]="1 이상의 정수";
  if(field.type==="date"){const s=String(v),d=new Date(s+"T00:00:00Z");if(!/^\d{4}-\d{2}-\d{2}$/.test(s)||!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==s)errors[field.key]="올바른 날짜"}
  if(field.type==="time"&&!/^([01]\d|2[0-3]):[0-5]\d$/.test(String(v)))errors[field.key]="올바른 시간";
 }
 if(form.fields.some(f=>f.key==="checkOut")&&values.checkIn&&values.checkOut&&values.checkOut<=values.checkIn)errors.checkOut="체크인 이후 날짜";
 if(form.fields.some(f=>f.key==="destination")&&values.origin&&values.destination&&values.origin.trim()===values.destination.trim())errors.destination="출발역과 다른 역";
 return {valid:!Object.keys(errors).length,errors,canSubmit:false};
}
export const coverage={industryCount:industryRegistry.length,templateCount:nativeTemplates.length,productTypeCount:bizItemTypes.length,providerFormsVerified:0,mappingOrigin:"hitel_design"};

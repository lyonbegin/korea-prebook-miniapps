// HITEL portal: independent UI contract derived from the APK field inventory.
// The observed field vocabulary is not a verified live response schema.
export const evidence={artifact:"hitel_naver_apk_pipeline_v0.3.zip",sha256:"24730e4cd6c96e1ef8c2ace8d7a7ca3b46429d0819551ae470592c42648c4d9b",source:"output/query_contracts.json",runtimeVerified:false};
export const operations=Object.freeze({
 BookingTabShortCutLayout:["rows","items","key","label","iconUrl","bubbleHighlight","landing","showAllIcon"],
 BookingTabShortCutGroup:["groups","label","items","key","iconUrl","landing"],
 BookingTabComponentLayout:["components","categoryChips","key","label","isSelected","template","zoneDivisionFirstCount","zoneDivisionLazyFetchingCount"],
 BookingTabComponent:["metadata","key","template","label","groups","items","placeInfo","bizItemInfo","commercialTravelInfo","customInfo","nudgeBannerInfo","landing","thumbnailUrl","hasBooking"],
 BookingTabHomeBanner:["items","id","imageUrl","landing"],
 BookingTabSearchPageShortCut:["items","key","label","iconUrl","landing"],
 BookingTabSearchFilterShortCut:["items","id","label","style","iconUrl","landing"],
 searchPlace:["placeList","businesses","items","id","name","category","address","distance","coordinate"],
 searchNearByPlace:["placeList","businesses","items","id","name","category","address","distance","coordinate"],
 placeList:["filtersInfo","filters","businesses","total","realTimeBookingInfo","bookingBusinessId","bookingUrl","itemId","itemName","timeSlots","date","time","available","reservationPeopleNumber","min","max","popularMenus","visitorReviews","price"],
 GetPlace:["nmapSummaryBusiness","name","businessType","category","address","images","booking","buttons","phone","openNow","visitorReviewScore"],
 PlaceDetail:["placeDetail","categoryCode","categoryPath","businessHours","beautyStyles","hotel","foreignPatients","popupStore","fineDining","themeparkAttraction","parkingInfo","evChargingStation","hikingCourse","naverBooking","topPhotos","visitorReviews"],
 MenuSheetPlaceDetail:["placeDetail","address","category","images"]
});
const arr=x=>Array.isArray(x)?x:[];
const str=x=>typeof x==="string"?x:"";
const obj=x=>x!==null&&typeof x==="object"&&!Array.isArray(x)?x:{};
const num=x=>typeof x==="number"&&Number.isFinite(x)?x:null;
function safeUrl(v){try{const u=new URL(v);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null}catch{return null}}
export function landing(v){const o=obj(v);return {webUrl:safeUrl(o.webUrl),appScheme:typeof o.appScheme==="string"&&/^nmap:\/\//.test(o.appScheme)?o.appScheme:null}}
function item(x){const o=obj(x);return {key:str(o.key)||str(o.id),label:str(o.label),iconUrl:safeUrl(o.iconUrl),landing:landing(o.landing)}}
export function categories(layout,group){
 const seen=new Set(), rows=arr(obj(layout).rows).map(r=>arr(obj(r).items).map(item).filter(x=>x.key&&x.label));
 const groups=arr(obj(group).groups).map(g=>({label:str(g.label),items:arr(g.items).map(item).filter(x=>x.key&&x.label)}));
 const index=[];for(const x of [...rows.flat(),...groups.flatMap(g=>g.items)])if(!seen.has(x.key)){index.push(x);seen.add(x.key)}
 return {rows,groups,index};
}
export function card(raw){
 const r=obj(raw),variants=[["place",r.placeInfo],["booking",r.bizItemInfo],["travel",r.commercialTravelInfo],["custom",r.customInfo],["nudge",r.nudgeBannerInfo]],selected=variants.find(([,v])=>v&&typeof v==="object");
 if(!selected)return {type:"unknown",title:str(r.label)||"지원되지 않는 카드",id:str(r.id),landing:landing(r.landing)};
 const [type,d]=selected;
 return {type,id:String(d.placeId??d.bizItemId??d.productId??d.customSourceId??r.id??""),title:str(d.name)||str(d.productName)||str(r.label)||"이름 미제공",address:typeof d.address==="string"?d.address:"",price:num(d.price),thumbnailUrl:safeUrl(r.thumbnailUrl),landing:landing(r.landing),raw:d};
}
export function compose(layout,components){
 const byKey=new Map(arr(components).map(x=>[str(obj(x.metadata).key)||str(x.key),x]));
 return arr(obj(layout).components).map(c=>{
 const m=obj(c),d=obj(byKey.get(str(m.key)));
 return {key:str(m.key),label:str(m.label),template:str(m.template)||"UNSPECIFIED",chips:arr(m.categoryChips).map(x=>({key:str(x.key),label:str(x.label),selected:x.isSelected===true})),cards:[...arr(d.items),...arr(d.groups).flatMap(g=>arr(g.items))].map(card),contentMissing:!byKey.has(str(m.key))};
 });
}
export function normalizePlace(raw){
 const r=obj(raw);
 return {id:String(r.id??r.placeId??""),name:str(r.name),category:str(r.category),address:str(r.fullRoadAddress)||str(r.fullAddress)||str(r.address),distance:num(r.distance),coordinate:obj(r.coordinate),businessHours:obj(r.businessHours),popularMenus:arr(r.popularMenus),visitorReviews:obj(r.visitorReviews),booking:reservation(r.realTimeBookingInfo)};
}
export function search(places,query,category=""){const q=query.trim().toLocaleLowerCase();return arr(places).filter(p=>(!category||p.category===category)&&(!q||[p.name,p.category,p.address].join(" ").toLocaleLowerCase().includes(q)))}
export function reservation(raw){
 const r=obj(raw),people=obj(r.reservationPeopleNumber),min=num(people.min),max=num(people.max);
 const validBounds=Number.isInteger(min)&&Number.isInteger(max)&&min>=1&&max>=min;
 const slots=arr(r.timeSlots).map(t=>({date:str(t.date),time:str(t.time),available:t.available===true})).filter(t=>t.date&&t.time);
 return {itemId:String(r.itemId??""),itemName:str(r.itemName),bookingUrl:safeUrl(r.bookingUrl),slots,people:validBounds?{min,max}:null,hasMultipleBookingItems:r.hasMultipleBookingItems===true};
}
export function validateReservation(form,selection){
 const f=obj(form),s=obj(selection),errors=[];
 if(!f.itemId)errors.push("예약상품 미확인");
 if(f.hasMultipleBookingItems)errors.push("복수 예약상품 선택 구조 미검증");
 if(!arr(f.slots).some(t=>t.date===s.date&&t.time===s.time&&t.available))errors.push("예약 가능 시간 선택 필요");
 if(f.people&&(!Number.isInteger(s.people)||s.people<f.people.min||s.people>f.people.max))errors.push("예약 인원 범위 오류");
 if(!f.people)errors.push("예약 인원 조건 미확인");
 if(!f.bookingUrl)errors.push("예약 연결 주소 미확인");
 return {valid:!errors.length,errors,canSubmit:false,mode:"external_handoff_only"};
}
export const industries=[
 ["food","음식점",["fineDining"],["좌석","코스","예약금"]],
 ["beauty","미용",["beautyStyles"],["시술","담당자","소요시간"]],
 ["hotel","숙박",["hotel"],["객실","체크인","체크아웃"]],
 ["medical","병원",["foreignPatients"],["진료과","의료진"]],
 ["popup","팝업스토어",["popupStore"],["회차별 조건"]],
 ["themepark","테마파크",["themeparkAttraction"],["이용권","회차"]],
 ["parking","주차장",["parkingInfo"],["예약 가능 구역"]],
 ["ev","전기차 충전",["evChargingStation"],["예약 지원 여부"]],
 ["hiking","등산",["hikingCourse"],["체험상품"]]
].map(([key,label,detailFields,unverifiedFields])=>({key,label,detailFields,unverifiedFields,source:"PlaceDetail",status:"static_model_only"}));
export function detailSections(detail){return industries.flatMap(i=>i.detailFields.filter(f=>obj(detail)[f]!=null).map(f=>({industry:i.key,field:f,value:detail[f],status:"adapter_input"})))}
export function normalize(input){
 const x=obj(input);
 if(!["fixture","authorized_input"].includes(x.mode))throw Error("mode must be fixture or authorized_input");
 return {mode:x.mode,category:categories(x.shortcutLayout,x.shortcutGroup),sections:compose(x.componentLayout,x.components),places:arr(x.places).map(normalizePlace),banners:arr(obj(x.homeBanner).items).map(i=>({id:str(i.id),imageUrl:safeUrl(i.imageUrl),landing:landing(i.landing)})),searchShortcuts:arr(obj(x.searchShortcuts).items).map(item),filterShortcuts:arr(obj(x.filterShortcuts).items).map(item)};
}
export function mapHandoff(mode,appname,destination){
 if(!["map","search","route/public","route/car","route/walk","route/bicycle","navigation"].includes(mode)||!appname)throw Error("unsupported handoff");
 const p=new URLSearchParams({appname});
 if(mode==="search"){if(!destination?.query)throw Error("query required");p.set("query",destination.query)}
 if(mode.startsWith("route/")||mode==="navigation"){
 const {lat,lng,name}=obj(destination);if(!Number.isFinite(lat)||!Number.isFinite(lng)||Math.abs(lat)>90||Math.abs(lng)>180)throw Error("coordinates required");p.set("dlat",lat);p.set("dlng",lng);if(name)p.set("dname",name);
 }
 return "nmap://"+mode+"?"+p.toString();
}

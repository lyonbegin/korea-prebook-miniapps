// Offline ingestion of explicitly authorized GraphQL response exports.
 // Response paths are from the indexed APK query literals, not invented endpoint URLs.
export const SOURCE={apkSha256:"4985a3914c54f11133c3ee29ce1f6cd8d10e5be49d0733439e601430dd4d0637",operations:13,fieldPaths:892,bookingFieldPaths:17,sourceKind:"static_query_selection",runtimeVerified:false};
export const roots={BookingTabShortCutLayout:"bookingTabShortCutLayout",BookingTabShortCutGroup:"bookingTabShortCutGroup",BookingTabComponentLayout:"bookingTabComponentLayout",BookingTabComponent:"bookingTabComponent",BookingTabHomeBanner:"bookingTabHomeBanner",BookingTabSearchPageShortCut:"bookingTabSearchPageShortCut",BookingTabSearchFilterShortCut:"bookingTabSearchFilterShortCut",searchPlace:"placeList",searchNearByPlace:"placeList",placeList:"placeList",GetPlace:"nmapSummaryBusiness",PlaceDetail:"placeDetail",MenuSheetPlaceDetail:"placeDetail"};
const obj=x=>x&&typeof x==="object"&&!Array.isArray(x)?x:{};
const arr=x=>Array.isArray(x)?x:[];
const text=x=>typeof x==="string"?x:"";
const pickAddress=x=>typeof x==="string"?x:text(obj(x).fullRoadAddress)||text(obj(x).fullAddress)||text(obj(x).formattedAddress)||text(obj(x).address);
const pickCategory=x=>typeof x==="string"?x:text(obj(x).category);
export const bookingPaths=["alarmNotificationUrl","bookingBusinessId","bookingUrl","description","hasMultipleBookingItems","itemId","itemName","reservationPeopleNumber","reservationPeopleNumber.max","reservationPeopleNumber.min","seeMoreUrl","timeSlots","timeSlots.available","timeSlots.date","timeSlots.isAlarmNotificationAvailable","timeSlots.time","timeSlots.timeRaw"].map(p=>"placeList.businesses.items.realTimeBookingInfo."+p);
export const detailFields=["beautyStyles","hotel","foreignPatients","popupStore","fineDining","themeparkAttraction","parkingInfo","evChargingStation","hikingCourse","hydrogenStation","opinet","queuing","placeTheme","shopWindow","restArea","shelter","mountain"];
export function ingest(envelope){
 const input=obj(envelope);
 if(!["fixture","authorized_input"].includes(input.mode))throw Error("explicit source mode required");
 if(!Array.isArray(input.responses))throw Error("response array required");
 const dataByOp=new Map(),audit=[];
 for(const entry of input.responses){
  const operation=entry?.operation;
  if(!Object.hasOwn(roots,operation))throw Error("unsupported operation");
  if(!entry.response||typeof entry.response!=="object")throw Error("response object required");
  if(input.mode==="authorized_input"&&(!text(entry.sourceRef)||!text(entry.observedAt)||!Number.isFinite(Date.parse(entry.observedAt))))throw Error("source reference and observed time required");
  const root=obj(entry.response.data)[roots[operation]];
  if(root==null||typeof root!=="object"||arr(entry.response.errors).length){audit.push({operation,state:"missing_or_error"});continue}
  const list=dataByOp.get(operation)||[];list.push(root);dataByOp.set(operation,list);
  audit.push({operation,state:"accepted_input",sourceRef:text(entry.sourceRef),observedAt:text(entry.observedAt)});
 }
 const all=k=>dataByOp.get(k)||[],first=k=>all(k)[0]||{};
 const placeById=new Map();
 for(const k of ["searchPlace","searchNearByPlace","placeList"]){
  for(const r of all(k))for(const p of arr(obj(r.businesses).items)){
   if(p.id==null||String(p.id)==="")continue;
   const prior=placeById.get(String(p.id))||{};
   placeById.set(String(p.id),{...prior,...p,id:String(p.id),name:text(p.name)||prior.name||"",category:pickCategory(p.category)||prior.category||"",address:pickAddress(p.address)||prior.address||"",realTimeBookingInfo:p.realTimeBookingInfo??prior.realTimeBookingInfo});
  }
 }
 const details={};
 for(const d of all("PlaceDetail")){
  if(d.id==null||String(d.id)==="")continue;
  details[String(d.id)]={id:String(d.id),name:text(d.name),address:pickAddress(d.address),category:pickCategory(d.category),categoryInfo:obj(d.category),sections:Object.fromEntries(detailFields.filter(k=>d[k]!=null).map(k=>[k,d[k]])),bookingPromotion:obj(d.naverBooking).promotionTitle??null};
 }
 const rawList=all("placeList");
 const filters=rawList.flatMap(r=>arr(obj(r.filtersInfo).filters).map(f=>({key:f.key,separator:f.separator,selectedValue:f.selectedValue,unselectValue:f.unselectValue,items:arr(f.items).map(i=>({id:i.id,name:i.name,value:i.value,iconUrl:i.iconUrl,clickCode:i.clickCode}))})));
 const shortcutLayout=first("BookingTabShortCutLayout"),shortcutGroup=first("BookingTabShortCutGroup"),layout=first("BookingTabComponentLayout"),components=all("BookingTabComponent");
 const bookingCandidates=[...placeById.values()].filter(p=>p.realTimeBookingInfo&&typeof p.realTimeBookingInfo==="object").map(p=>({placeId:p.id,itemId:p.realTimeBookingInfo.itemId??null,hasTimeSlots:arr(p.realTimeBookingInfo.timeSlots).length>0,hasPeopleBounds:p.realTimeBookingInfo.reservationPeopleNumber!=null,hasBookingUrl:!!text(p.realTimeBookingInfo.bookingUrl),completeFormVerified:false}));
 return {mode:input.mode,shortcutLayout,shortcutGroup,componentLayout:layout,components,homeBanner:first("BookingTabHomeBanner"),searchShortcuts:first("BookingTabSearchPageShortCut"),filterShortcuts:first("BookingTabSearchFilterShortCut"),places:[...placeById.values()],details,filters,bookingCandidates,audit,coverage:{operationsAccepted:dataByOp.size,categoryGroups:arr(shortcutGroup.groups).length,layoutComponents:arr(layout.components).length,placeRecords:placeById.size,detailRecords:Object.keys(details).length,bookingCandidates:bookingCandidates.length,completeBookingForms:0,providerRuntimeVerified:false,fullCoverageVerified:false}};
}
export function readiness(result){
 const c=result.coverage;
 return {state:result.mode==="fixture"?"FIXTURE_ONLY":"AUTHORIZED_INPUT_UNVERIFIED",missing:[...Object.keys(roots).filter(k=>!result.audit.some(a=>a.operation===k&&a.state==="accepted_input"))],complete:false,liveAvailabilityVerified:false,formSubmissionVerified:false,coverage:c};
}

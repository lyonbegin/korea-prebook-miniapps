import {MedicalScreen} from "./ui/MedicalScreen";
import {MedicalHub,medicalRoute} from "./ui/MedicalHub";
import React,{useCallback,useEffect,useState} from "react";
import {readRoute,pushRoute} from "./lib/navigation";
import {aiRoute} from "./lib/platformContext";
import {trackRecent,toggleLike,isLiked} from "./lib/platformStore";
import {loadSnapshotRoute} from "./lib/staticSnapshot";
import CareDirectory from "./ui/CareDirectory";
import {ErrorState,EmptyState} from "./ui/Components";
import {InquiriesScreen} from "./ui/InquiryPanel";
import {DistrictFilterScreen} from "./ui/DistrictFilter";
import PlatformShell from "./ui/PlatformShell";
import RiverConcierge from "./ui/RiverConcierge";
import {SearchScreen,SearchResultsScreen,ListingScreen,EventScreen,HospitalScreen,DoctorScreen,ArticleScreen,SavedScreen,AccessLimitedScreen} from "./ui/Screens";

const SAVED_KEY="unni_clone_saved_pages_v2";
function readSaved(){try{const r=JSON.parse(localStorage.getItem(SAVED_KEY)||"[]");return Array.isArray(r)?r:[]}catch{return[]}}
function fullRoute(){return readRoute();}
function useNavigation(){
 const[route,setRoute]=useState(fullRoute);
 useEffect(()=>{const f=()=>{setRoute(fullRoute());window.scrollTo(0,0)};window.addEventListener("popstate",f);window.addEventListener("hashchange",f);return()=>{window.removeEventListener("popstate",f);window.removeEventListener("hashchange",f)}},[]);
 const go=useCallback(path=>{if(typeof path!=="string"||!path.startsWith("/")||path.startsWith("//"))return;pushRoute(path);setRoute(fullRoute());scrollTo(0,0)},[]);
 return[route,go];
}
function useSource(route){
 const[state,setState]=useState({data:null,loading:true,error:""});
 const[version,setVersion]=useState(0);
 const refresh=useCallback(()=>setVersion(x=>x+1),[]);
 useEffect(()=>{
  if(["/search","/inquiries","/saved"].includes(route)){setState({data:null,loading:false,error:""});return;}
  let active=true;
  setState({data:null,loading:true,error:""});
  loadSnapshotRoute(route).then(data=>{if(active)setState({data,loading:false,error:""})}).catch(e=>{if(active)setState({data:null,loading:false,error:String(e.message||e)})});
  return()=>{active=false};
 },[route,version]);
 return {...state,refresh};
}
function medicalContext(data,route,payload={}){const option=payload.option||{},clinic=payload.clinic||{},doctor=payload.doctor||{};return {category:"medical",service:data.pageTitle,serviceId:data.id||"",provider:clinic.name||"",providerId:clinic.id||"",expert:doctor.name||"",expertId:doctor.id||"",option:option.title||"",optionId:option.sourceOptionId||"",price:option.prices?.salePrice||option.price||"",address:data.clinicAddress||data.detail?.hospital?.address||"",source:route};}
function Catalog({route,go}){
 const{data,loading,error,refresh}=useSource(route);
 const[selectionRoute,setSelectionRoute]=useState(fullRoute);
 useEffect(()=>setSelectionRoute(route),[route]);
 useEffect(()=>{const sync=()=>setSelectionRoute(fullRoute());window.addEventListener("unni:optionchange",sync);return()=>window.removeEventListener("unni:optionchange",sync)},[]);
 const[saved,setSaved]=useState(readSaved);
 const[query,setQuery]=useState("");
 useEffect(()=>{
   // Mobile browsers and automation emulators may report a layout viewport
   // taller than the actually visible/touchable device viewport. Measure the
   // inset and apply it consistently to body-level fixed actions and dialogs.
   const update=()=>{
     const visual=window.visualViewport;
     const screenH=window.screen?.height||window.innerHeight;
     const visibleH=Math.min(window.innerHeight,screenH,visual?.height||window.innerHeight);
     const inset=Math.max(0,Math.round(window.innerHeight-visibleH));
     document.documentElement.style.setProperty("--unni-physical-bottom",inset+"px");
     document.documentElement.style.setProperty("--unni-visible-height",visibleH+"px");
   };
   // On iOS and headless mobile Chromium, layout viewport height can change
   // after mount without a window resize. Recompute on route transitions and
   // after the browser has settled its visual viewport.
   update();
   const frame=window.requestAnimationFrame(update);
   const delayed=[120,550,1450].map(ms=>window.setTimeout(update,ms));
   window.addEventListener("resize",update);
   window.visualViewport?.addEventListener("resize",update);
   window.visualViewport?.addEventListener("scroll",update);
   return()=>{window.cancelAnimationFrame(frame);delayed.forEach(clearTimeout);
     window.removeEventListener("resize",update);
     window.visualViewport?.removeEventListener("resize",update);
     window.visualViewport?.removeEventListener("scroll",update)};
 },[route]);
 const parsedQuery=new URLSearchParams(route.split("?")[1]||"");
 useEffect(()=>{if(data?.detailKind&&["events","hospitals","doctors"].includes(data.detailKind)&&data.pageTitle)trackRecent({path:route.split("?")[0],title:data.pageTitle,categoryId:"medical",kind:data.detailKind});},[route,data?.pageTitle,data?.detailKind]);
 const liked=isLiked(selectionRoute)||saved.includes(selectionRoute);
 function toggleSave(){
  const current=fullRoute(), next=saved.filter(x=>x!==current);
  if(!liked||isLiked(current))toggleLike({path:current,title:data.pageTitle,categoryId:"medical"});
  setSaved(next);localStorage.setItem(SAVED_KEY,JSON.stringify(next));
 }
 return <>
      {route==="/search"?<SearchScreen go={go} query={query} setQuery={setQuery}/>
    :route==="/saved"?<SavedScreen go={go} saved={saved}/>
    :route==="/inquiries"?<InquiriesScreen/>
    :loading?<div className="loading-screen"><div className="loading-wheel"/><strong>의료 정보를 불러오고 있습니다</strong><small></small></div>
    :error?<ErrorState error={error} refresh={refresh} route={route}/>
     :data?.medical&&route.startsWith("/care/")?<CareDirectory route={route} data={data} go={go}/>
     :data?.medical?<><MedicalScreen key={route} data={data} go={go} params={data.selection||parsedQuery}/>{!parsedQuery.has("id")&&parsedQuery.has("focus")&&<RiverConcierge className="hp-river-sticky" onClick={()=>go(aiRoute({category:"medical",service:parsedQuery.get("group"),source:route}))}/>}</>
    :data&&route.split("?")[0]==="/category/medical"?<MedicalHub data={data} go={go}/>

    :data&&route.startsWith("/district-filter")?<DistrictFilterScreen route={route} data={data} go={go}/>
    :data&&route.startsWith("/search?")?<SearchResultsScreen route={route} data={data} go={go}/>
    :data?.snapshotItem?<section className="d2-detail"><div className="d2-top"><h1>{data.pageTitle}</h1>{data.snapshotItem.image&&<img width="100%" src={data.snapshotItem.image} alt=""/>}<p>{data.snapshotItem.summary}</p><p>저장된 요약 정보입니다.</p></div></section>
    :data?.detailKind==="events"?<EventScreen route={route} data={data} go={go} isSaved={liked} onSave={toggleSave} onConsult={payload=>go(aiRoute(medicalContext(data,fullRoute(),payload)))}/>
    :data?.detailKind==="hospitals"?<HospitalScreen route={route} data={data} go={go} isSaved={liked} onSave={toggleSave} onConsult={payload=>go(aiRoute(medicalContext(data,fullRoute(),payload)))}/>
    :data?.detailKind==="doctors"?<DoctorScreen route={route} data={data} go={go} onConsult={payload=>go(aiRoute(medicalContext(data,fullRoute(),payload)))}/>
    :data?.detailKind==="contents"?<ArticleScreen route={route} data={data} go={go}/>
    :data&&(/^(\/events|\/hospitals|\/contents)/.test(route))?<ListingScreen route={route} data={data} go={go} query={query} setQuery={setQuery}/>
    :data?<AccessLimitedScreen data={data} route={route}/>
    :<EmptyState route={route}/>}
 </>;
}
export default function App(){
 const[current,go]=useNavigation(),route=medicalRoute(current),path=route.split("?")[0];
 const platform=path==="/"||path==="/my"||path==="/ai"||path==="/platform/search"||(path.startsWith("/category/")&&path!=="/category/medical");
 return <PlatformShell route={route} go={go}>{!platform&&<Catalog key={route} route={route} go={go}/>}</PlatformShell>;
}

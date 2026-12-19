import React,{useCallback,useEffect,useState} from "react";
import {ArrowLeft,Home,Menu,Search,Sparkles,UserRound,X,ChevronRight} from "lucide-react";
import {readRoute,pushRoute} from "./lib/navigation";
import {aiRoute,bookingRoute} from "./lib/platformContext";
import {loadSnapshotRoute} from "./lib/staticSnapshot";
import {SourceLink} from "./ui/Components";
import {SourceFooter,ErrorState,EmptyState} from "./ui/Components";
import {InquiryPanel,InquiriesScreen} from "./ui/InquiryPanel";
import {DistrictFilterScreen} from "./ui/DistrictFilter";
import PlatformShell from "./ui/PlatformShell";
import {HomeScreen,SearchScreen,SearchResultsScreen,ListingScreen,EventScreen,HospitalScreen,DoctorScreen,ArticleScreen,SavedScreen,AccessLimitedScreen} from "./ui/Screens";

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
function medicalContext(data,route,payload={}){const option=payload.option||{},clinic=payload.clinic||{},doctor=payload.doctor||{};return {category:"medical",service:data.pageTitle,serviceId:data.id||"",provider:clinic.name||"",providerId:clinic.id||"",expert:doctor.name||"",expertId:doctor.id||"",option:option.title||"",optionId:option.sourceOptionId||"",price:option.prices?.salePrice||option.price||"",source:route};}
function FactualDetail({data,route,onBack,go}){
 const item=data.snapshotItem;
 return <section className="listing-page"><div className="listing-heading"><h1>{item.title}</h1></div>
 {item.image&&<img style={{width:"100%",maxHeight:300,objectFit:"contain"}} src={item.image} alt=""/>}
 <p>{item.summary}</p>{item.price&&<h2>{item.price}</h2>}{item.rating&&<p>Rating: {item.rating} ({item.reviewCount||"—"})</p>}
 <p className="small-muted">Saved listing record. Detailed options or information were not captured. No live lookup or booking is performed.</p>
 <button onClick={onBack}>Back to list</button> {item.external
   ? <a href={item.external} target="_blank" rel="noopener noreferrer">원문 정보 보기</a>
   : <SourceLink route={route}>Official details (external)</SourceLink>}<div className="factual-actions"><button onClick={()=>go(aiRoute({category:"medical",service:item.title,serviceId:item.id,source:route}))}>상담하기</button><button onClick={()=>go(bookingRoute({category:"medical",service:item.title,serviceId:item.id,source:route}))}>예약하기</button></div></section>;
}
function IconButton({label,onClick,children}){return <button type="button" className="icon-button" aria-label={label} onClick={onClick}>{children}</button>;}
function Catalog({route,go}){
 const{data,loading,error,refresh}=useSource(route);
 const[selectionRoute,setSelectionRoute]=useState(fullRoute);
 useEffect(()=>setSelectionRoute(route),[route]);
 useEffect(()=>{const sync=()=>setSelectionRoute(fullRoute());window.addEventListener("unni:optionchange",sync);return()=>window.removeEventListener("unni:optionchange",sync)},[]);
 const[saved,setSaved]=useState(readSaved),[dialog,setDialog]=useState(false),[menu,setMenu]=useState(false),[consultSelection,setConsultSelection]=useState(null);
 const[query,setQuery]=useState(""),[menuVersion,setMenuVersion]=useState(0);
 const[promo,setPromo]=useState(()=>sessionStorage.getItem("unni_promo_hide")!=="1");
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
 useEffect(()=>{setDialog(false);setMenu(false);setQuery(parsedQuery.get("q")||parsedQuery.get("category")||"")},[route]);
 const [sheet,setSheet]=useState("");
 const title=data?.pageTitle||"";
 const toggleSave=useCallback(()=>setSaved(previous=>{const current=fullRoute();const next=previous.includes(current)?previous.filter(x=>x!==current):[...previous,current];localStorage.setItem(SAVED_KEY,JSON.stringify(next));return next;}),[]);
 const active=route==="/"?"home":route.startsWith("/hospitals")||route.startsWith("/doctors")?"clinics":
  route.startsWith("/events")||route.startsWith("/search")?"procedures":route==="/saved"?"saved":route.startsWith("/contents")?"columns":"more";
 return <div className="app-background"><div className="app-shell">
  {promo&&<div className="source-app-banner">
    <button type="button" className="source-app-dismiss" aria-label="Dismiss app banner" onClick={()=>{sessionStorage.setItem("unni_promo_hide","1");setPromo(false)}}><X size={16}/></button>
    <strong>Sign up now and enjoy exclusive benefits right away!</strong>
    <a href="https://unni.app/us/download" target="_blank" rel="noopener noreferrer">App Download</a>
  </div>}
  <header className="app-header"><div className="header-row">
    {route==="/"
      ?<button type="button" className="source-region" onClick={()=>go("/district-filter?returnToHome=true")}><span className="source-logo-mark">◢</span>Select Region<ChevronRight size={15}/></button>
      :<><IconButton label="Back" onClick={()=>history.length>1?history.back():go("/")}><ArrowLeft size={23}/></IconButton>
       <button type="button" className="source-uni-logo" onClick={()=>go("/")}><span className="source-logo-mark">◢</span><b>unni</b></button></>}
    <div className="header-spacer"/>
    {route!=="/"&&<IconButton label="Search" onClick={()=>go("/search")}><Search size={23}/></IconButton>}
    <a className="source-original-login" href="https://unni.app/us" target="_blank" rel="noopener noreferrer" title="Opens official UNNI website for sign-in">Log in/Sign-up</a>
    <IconButton label="메뉴 및 설정" onClick={()=>setMenu(v=>!v)}>{menu?<X size={19}/>:<Menu size={19}/>}</IconButton>
  </div></header>
  {menu&&<aside className="dropdown-menu">{[["지역 설정","/district-filter?returnToHome=true"],["Home","/"],["Procedures","/events"],["Clinics","/hospitals"],["Beauty columns","/contents"],["Community","/community"],["My inquiries","/inquiries"],["Saved","/saved"]].map(([label,path])=><button key={label} onClick={()=>{setMenu(false);go(path)}}>{label}<ChevronRight size={16}/></button>)}</aside>}
  <main className="app-content">
   {data?.snapshotAt&&<p style={{fontSize:11,color:"#777",padding:"6px 12px",margin:0}}>Saved public catalog · {new Date(data.snapshotAt).toLocaleDateString("en-CA")} · prices not live</p>}
   {route==="/search"?<SearchScreen go={go} query={query} setQuery={setQuery}/>
    :route==="/saved"?<SavedScreen go={go} saved={saved}/>
    :route==="/inquiries"?<InquiriesScreen/>
    :loading?<div className="loading-screen"><div className="loading-wheel"/><strong>Loading procedures…</strong><small>Reading saved catalog from GitHub Pages</small></div>
    :error?<ErrorState error={error} refresh={refresh} route={route}/>
    :data&&route==="/"?<HomeScreen data={data} go={go}/>
    :data&&route.startsWith("/district-filter")?<DistrictFilterScreen route={route} data={data} go={go}/>
    :data&&route.startsWith("/search?")?<SearchResultsScreen route={route} data={data} go={go}/>
    :data?.snapshotItem?<FactualDetail data={data} route={route} go={go} onBack={()=>go(data.snapshotItem.type==="hospital"?"/hospitals":data.snapshotItem.type==="article"?"/contents":"/events")}/>
    :data?.detailKind==="events"?<EventScreen route={route} data={data} go={go} isSaved={saved.includes(selectionRoute)} onSave={toggleSave} onConsult={payload=>go(aiRoute(medicalContext(data,fullRoute(),payload)))} onBook={payload=>go(bookingRoute(medicalContext(data,fullRoute(),payload)))}/>
    :data?.detailKind==="hospitals"?<HospitalScreen route={route} data={data} go={go} isSaved={saved.includes(selectionRoute)} onSave={toggleSave} onConsult={payload=>go(aiRoute(medicalContext(data,fullRoute(),payload)))} onBook={payload=>go(bookingRoute(medicalContext(data,fullRoute(),payload)))}/>
    :data?.detailKind==="doctors"?<DoctorScreen route={route} data={data} go={go} onConsult={payload=>go(aiRoute(medicalContext(data,fullRoute(),payload)))} onBook={payload=>go(bookingRoute(medicalContext(data,fullRoute(),payload)))}/>
    :data?.detailKind==="contents"?<ArticleScreen route={route} data={data}/>
    :data&&(/^(\/events|\/hospitals|\/contents)/.test(route))?<ListingScreen route={route} data={data} go={go} query={query} setQuery={setQuery}/>
    :data?<AccessLimitedScreen data={data} route={route}/>
    :<EmptyState route={route}/>}
  </main>
  {(!data?.detailKind||route==="/")&&<nav className="source-global-bottom" aria-label="주요 메뉴" style={{gridTemplateColumns:"repeat(3,1fr)"}}>
    <button className={active==="home"?"active":""} onClick={()=>go("/")}><Home size={21}/><small>홈</small></button>
    <button onClick={()=>go("/ai")}><Sparkles size={21}/><small>AI 상담</small></button>
    <button onClick={()=>setSheet("MY")}><UserRound size={21}/><small>MY</small></button>
  </nav>}
  {sheet&&<div className="modal-backdrop" onClick={()=>setSheet("")}>
    <section className="modal-sheet" role="dialog" aria-label={sheet} onClick={e=>e.stopPropagation()}>
      <div className="modal-head"><h2>{sheet}</h2><button onClick={()=>setSheet("")} aria-label="닫기"><X size={20}/></button></div>
      {sheet==="MY"?[["저장한 항목","/saved"],["내 문의","/inquiries"]].map(([text,path])=>
        <button className="clinic-card" key={path} onClick={()=>{setSheet("");go(path)}}>{text}<ChevronRight size={18}/></button>)
        :<p>AI 에이전트 연결 준비 중입니다.</p>}
    </section>
  </div>}
  <SourceFooter/>
  <InquiryPanel open={dialog} onClose={()=>setDialog(false)} selection={consultSelection} title={title} route={route}/>
 </div></div>;
}


export default function App(){
 const[route,go]=useNavigation(),path=route.split("?")[0];
 const platform=path==="/"||path==="/my"||path==="/ai"||path==="/platform/search"||path.startsWith("/category/");
 return platform?<PlatformShell route={route} go={go}/>:<Catalog route={route} go={go}/>;
}

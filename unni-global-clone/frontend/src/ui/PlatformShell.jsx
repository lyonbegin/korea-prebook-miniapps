import React,{useEffect,useRef,useState} from "react";
import {ArrowLeft,ChevronDown,ChevronRight,Heart,Home,Menu,Search,Sparkles,UserRound,X} from "lucide-react";
import {loadSnapshotRoute} from "../lib/staticSnapshot";
import {CATEGORY_GROUPS,REGIONS} from "../lib/categoryConfig";
import {readRegion,saveRegion} from "../lib/platformStore";
import CategoryIcon from "./CategoryIcon";
import HitelHome from "./HitelHome";
import CategoryTemplate,{GlobalSearch} from "./CategoryTemplates";
import AiConsultation from "./AiConsultation";
import MyScreen from "./MyScreen";
import AppSettings from "./AppSettings";

export default function PlatformShell({route,go,children}){
  const[data,setData]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState(""),[version,setVersion]=useState(0),[panel,setPanel]=useState(""),[region,setRegion]=useState(readRegion);
  const dialog=useRef(null),root=pathOf(route),isHome=root==="/",mainPanel=panel==="menu"||panel==="region";
  function pathOf(value){return value.split("?")[0];}
  useEffect(()=>{if(children)return;let active=true;setLoading(true);setError("");loadSnapshotRoute(route).then(value=>{if(active){setData(value);setLoading(false);}}).catch(reason=>{if(active){setError(String(reason.message||reason));setLoading(false);}});return()=>{active=false};},[version,root]);
  useEffect(()=>{const element=dialog.current;if(!element)return;if(mainPanel&&!element.open)element.showModal();if(!mainPanel&&element.open)element.close();},[mainPanel]);
  useEffect(()=>{setPanel("");},[route]);
  useEffect(()=>{const open=()=>setPanel("settings");window.addEventListener("hitel:opensettings",open);return()=>window.removeEventListener("hitel:opensettings",open);},[]);
  function chooseRegion(value){setRegion(value);saveRegion(value);setPanel("");}
  function navigate(path){setPanel("");go(path);}
  const needsData=isHome||root==="/platform/search";
  return <div className="app-background hitel"><div className="app-shell">
    <header className="app-header"><div className="header-row">
      {isHome?<button className="icon-button" aria-label="전체 메뉴" onClick={()=>setPanel("menu")}><Menu/></button>:<button className="icon-button" aria-label="뒤로 가기" onClick={()=>history.length>1?history.back():go("/")}><ArrowLeft/></button>}
      <button className="source-uni-logo" onClick={()=>navigate("/")}><span className="source-logo-mark">◢</span><b>HITEL</b></button><div className="header-spacer"/>
      <div className="demo-desktop"><button onClick={()=>navigate("/ai")}><Sparkles size={16}/>AI 상담</button><button onClick={()=>navigate("/my")}>MY</button></div>
      <button className="source-region" onClick={()=>setPanel("region")}>{region}<ChevronDown size={15}/></button>
      {!isHome&&<button className="icon-button" aria-label="검색" onClick={()=>navigate("/platform/search")}><Search/></button>}
      <button className="icon-button" aria-label="관심 목록" onClick={()=>navigate("/my?tab=saved")}><Heart/></button>{!isHome&&<button className="icon-button" aria-label="메뉴 및 설정" onClick={()=>setPanel("menu")}><Menu/></button>}
    </div></header>
    <main className="app-content">
      {error&&needsData&&<div className="hp-errorbar"><span>저장된 공개 자료를 불러오지 못했습니다. 카테고리 화면은 계속 이용할 수 있습니다.</span><button onClick={()=>setVersion(v=>v+1)}>다시 시도</button></div>}
      {children||(isHome?<HitelHome data={data} loading={loading} go={go} region={region} onRegion={()=>setPanel("region")}/>:root==="/ai"?<AiConsultation route={route} go={go}/>:root==="/my"?<MyScreen go={go} route={route}/>:root==="/platform/search"?<GlobalSearch region={region} data={data} go={go} route={route}/>:<CategoryTemplate route={route} data={data} go={go} region={region} onRegion={()=>setPanel("region")}/>)}
    </main>
    <footer className="hp-platform-footer">HITEL · 저장된 공개 정보와 기기 내 초안을 사용하는 독립적인 UI 미리보기입니다. 실제 접수·결제·예약·취소는 연동된 제공처에서만 완료됩니다.</footer>
    <nav className="source-global-bottom" aria-label="하단 메뉴"><button className={isHome?"active":""} onClick={()=>navigate("/")}><Home size={23}/><small>홈</small></button><button className={root==="/ai"?"hh-ai active":"hh-ai"} onClick={()=>navigate("/ai")}><span><Sparkles size={24}/></span><small>AI 상담</small></button><button className={root==="/my"?"active":""} onClick={()=>navigate("/my")}><UserRound size={24}/><small>MY</small></button></nav>
    <dialog ref={dialog} aria-label={panel||"HITEL 메뉴"} className={panel==="menu"?"hh-drawer":""} onCancel={()=>setPanel("")} onClick={event=>{if(event.target===dialog.current)setPanel("");}}><div className="hh-panel"><div className="section-heading"><h2>{panel==="region"?"지역 선택":"전체 메뉴"}</h2><button aria-label="닫기" onClick={()=>setPanel("")}><X/></button></div>
      {panel==="menu"&&<><div className="hh-grid">{CATEGORY_GROUPS.map(config=><button key={config.id} onClick={()=>navigate(`/category/${config.id}`)}><span className="source-category-icon"><CategoryIcon name={config.icon}/></span>{config.name}</button>)}</div><div className="hh-menu-links"><button className="hh-row" onClick={()=>navigate("/my")}>MY 상담·예약 관리<ChevronRight size={18}/></button><button className="hh-row" onClick={()=>navigate("/inquiries")}>기존 문의 기록<ChevronRight size={18}/></button><h3>설정·계정</h3><button className="hh-row" onClick={()=>setPanel("region")}>선택 지역<ChevronRight size={18}/></button><button className="hh-row" onClick={()=>setPanel("settings")}>AI 연결·음성·추론 설정<ChevronRight size={18}/></button><button className="hh-row" onClick={()=>setPanel("data")}>내 기록·개인정보 관리<ChevronRight size={18}/></button><button className="hh-row" onClick={()=>setPanel("account")}>계정·동기화<ChevronRight size={18}/></button></div></>}
      {panel==="region"&&REGIONS.map(value=><button className="hh-row" key={value} onClick={()=>chooseRegion(value)}>{value}{region===value&&<span>선택됨</span>}</button>)}
    </div></dialog>
    <AppSettings panel={panel} onClose={next=>setPanel(next||"")} go={navigate}/>
  </div></div>;
}


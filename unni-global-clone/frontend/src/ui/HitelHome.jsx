import React,{useMemo,useState} from "react";
import "pretendard/dist/web/variable/pretendardvariable.css";
import "./hitel-home.css";
import {Search,ChevronLeft,ChevronRight,LayoutGrid,Star,Heart,X,MapPin} from "lucide-react";
import {CATEGORY_GROUPS,matchesRegion} from "../lib/categoryConfig";
import {readLikes,toggleLike} from "../lib/platformStore";
import {demoGroup} from "../lib/demoCatalog";
import "./demo.css";
import CategoryIcon from "./CategoryIcon";

export function openBanner(href,go){
  if(!href)return;
  if(/^https?:\/\//i.test(href)){
    try{const url=new URL(href);if(url.hostname==="unni.app")go(url.pathname.replace(/^\/us(?=\/|$)/,"")+(url.search||""));else window.open(url.href,"_blank","noopener,noreferrer");}catch{/* Invalid source links are ignored. */}
  }else go(href.replace(/^\/us(?=\/|$)/,""));
}

export function PromoCarousel({slides=[],go}){
  const[index,setIndex]=useState(slides.length>1?1:0);
  if(!slides.length)return null;
  const current=Math.min(index,slides.length-1),item=slides[current];
  const move=step=>setIndex(value=>(value+step+slides.length)%slides.length);
  return <section className="source-home-promotions" aria-label="추천 기획전">
    <div className="source-promo-card">
      <button className="source-promo-action" onClick={()=>openBanner(item.href,go)} aria-label={item.title||"기획전 열기"}>
        <img src={item.image} alt={item.title||"저장된 공개 기획전"}/>
        <span className="hh-copy"><small>{item.badge||"HITEL 큐레이션"}</small><strong>{item.title||"공개 서비스 둘러보기"}</strong>{item.tagline||"저장된 공개 자료에서 확인할 수 있습니다."}</span>
      </button>
      <span className="source-promo-position">{current+1} / {slides.length}</span>
    </div>
    {slides.length>1&&<><button aria-label="이전 배너" className="source-promo-prev" onClick={()=>move(-1)}><ChevronLeft size={18}/></button><button aria-label="다음 배너" className="source-promo-next" onClick={()=>move(1)}><ChevronRight size={18}/></button></>}
  </section>;
}

function realOffers(data){
  const sections=data?.homeSections||[],fromSections=sections.flatMap(section=>section.events||[]),all=[...fromSections,...(data?.events||[])];
  return [...new Map(all.filter(item=>item?.path).map(item=>[item.path,item])).values()];
}

export default function HitelHome({data,loading,go,region,onRegion}){
  const[showAll,setShowAll]=useState(false),[query,setQuery]=useState(""),[likes,setLikes]=useState(readLikes);
  const offers=useMemo(()=>realOffers(data).filter(item=>matchesRegion(item,region)),[data,region]),visible=showAll?CATEGORY_GROUPS:[...CATEGORY_GROUPS.slice(0,3),CATEGORY_GROUPS.at(-1),...CATEGORY_GROUPS.slice(4,9)];
  function pick(id,index,offset){
    const choices=demoGroup(id).filter(x=>x.typeIndex===index&&x.variant===0&&matchesRegion(x,region));
    return choices[offset%choices.length];
  }
  const rows=[
    ["우리 동네에서 찾는 하루","jobs", [["jobs",0],["food",13],["beauty",0],["shops",0]]],
    ["가족을 위한 돌봄과 배움","childcare",[["childcare",4],["eldercare",7],["education",1],["pets",8]]],
    ["집 안팎의 일을 맡길 때","cleaning",[["cleaning",2],["repair",1],["moving",3],["auto",4]]],
    ["집에서 시작하는 상담","professional",[["medical",8],["professional",0],["fortune",1],["digital",1]]],
    ["이번 주말, 새로운 경험","travel",[["travel",7],["events",4],["fitness",2],["manufacturing",9]]]
  ];
  function like(item){toggleLike({...item,categoryId:item.categoryId||"medical"});setLikes(readLikes());}
  function submit(event){event.preventDefault();const value=query.trim();if(value)go("/platform/search?q="+encodeURIComponent(value));}
  return <>
    <form className="hero-search source-search hitel-search" onSubmit={submit}><label><Search size={21}/><input aria-label="통합검색" placeholder="서비스, 업체, 일자리를 검색해 보세요" value={query} onChange={event=>setQuery(event.target.value)}/>{query&&<button type="button" aria-label="검색어 지우기" onClick={()=>setQuery("")}><X size={18}/></button>}</label><button className="hh-search-submit" type="submit">검색</button></form>

    <div className="hh-grid">{visible.map((config,index)=><button key={config.id} onClick={()=>go(`/category/${config.id}`)}><span className={`source-category-icon hue-${index%5}`}><CategoryIcon name={config.icon}/></span>{config.name}</button>)}
      {!showAll&&<button onClick={()=>setShowAll(true)}><span className="source-category-icon"><LayoutGrid size={24}/></span>전체보기</button>}
    </div>
    {showAll&&<div className="hh-show-less"><button onClick={()=>{setShowAll(false);window.scrollTo({top:0,behavior:"smooth"});}}>카테고리 접기</button></div>}
    <div className="demo-intents">{[["오늘 하루 알바","jobs",0],["탈모 진료","medical",8],["하원 동행","childcare",4],["야간 돌봄","childcare",9],["원룸 청소","cleaning",2],["타로 상담","fortune",1]].map(([name,id,i])=><button key={name} onClick={()=>go("/category/"+id+"/list?tab=services&sub="+i)}>{name}</button>)}</div>
    <p className="demo-note">서비스 체험용 가상 예시입니다. 업체·가격·일정·후기는 실제 정보가 아닙니다.</p>
    {rows.map(([heading,id,picks],r)=><section className="home-section demo-row" key={id}>
      <div className="section-heading"><div><small>{["HITEL PICK","FAMILY","HOME CARE","ONLINE","WEEKEND"][r]}</small><h2>{heading}</h2></div><button onClick={()=>go("/category/"+id)}>{CATEGORY_GROUPS.find(c=>c.id===id).name}<ChevronRight size={16}/></button></div>
      <div className="offer-grid">{picks.map(([key,i],j)=>pick(key,i,key==="medical"?0:j)).filter(Boolean).map(item=>{
        const saved=likes.some(x=>x.path===item.path);
        return <article className="offer-card" key={item.path}>
          <button className="hh-open" onClick={()=>go(item.path)}>
            <span className="offer-media"><img src={item.image} alt="" loading={r?"lazy":"eager"}/><span className="demo-tag">예시 · {item.address.replace("서울 ","")}</span></span>
            <span className="offer-info"><span className="offer-subtitle">{item.providerName} · {item.when}</span><span className="offer-title">{item.title}</span><span className="offer-price-line"><b>{item.price}</b> <small>{item.unit}</small></span></span>
          </button>
          <button className="hh-heart" aria-label={item.title+" 관심등록"} aria-pressed={saved} onClick={()=>like(item)}><Heart size={21} fill={saved?"#ff603b":"#0003"}/></button>
        </article>;
      })}</div>
      {r===0&&<button className="demo-river" onClick={()=>go("/ai")}><span>AI 리버</span>조건을 말씀해 주시면 함께 찾아드려요<ChevronRight size={17}/></button>}
    </section>)}
    <PromoCarousel slides={data?.homeBanners||[]} go={go}/>
    <section className="home-section original-home-deals">
      <div className="section-heading"><div><small>PUBLIC CATALOG</small><h2>의료·건강 공개 자료</h2></div><button onClick={()=>go("/category/medical/list?tab=services&public=1")}>더보기<ChevronRight size={16}/></button></div>
      {data?.snapshotAt&&<p className="hh-note compact">저장된 공개 자료 · {new Date(data.snapshotAt).toLocaleDateString("ko-KR")} · 가격과 이용 가능 여부는 실시간이 아닙니다.</p>}
      {loading&&!offers.length?<p className="hh-empty">저장된 공개 서비스를 불러오고 있습니다.</p>:offers.length?<div className="offer-grid">{offers.slice(0,4).map(item=><article className="offer-card" key={item.path}>
        <button className="hh-open" onClick={()=>go(item.path)}><span className="offer-media">{item.image?<img src={item.image} alt="" loading="lazy"/>:<span className="no-photo">등록된 사진 없음</span>}</span><span className="offer-info"><span className="offer-subtitle">{item.summary||"의료·건강 공개 자료"}</span><span className="offer-title">{item.title}</span><span className="offer-price-line">{item.price&&<b>{item.price}</b>}{item.rating&&<span><Star size={13} fill="currentColor"/>{item.rating}</span>}</span></span></button>
        <button className="hh-heart" aria-label={item.title+" 관심등록"} aria-pressed={likes.some(x=>x.path===item.path)} onClick={()=>like(item)}><Heart size={21} fill={likes.some(x=>x.path===item.path)?"#ff603b":"#0003"}/></button>
      </article>)}</div>:<div className="hh-empty"><p>표시할 저장된 공개 서비스가 없습니다.</p><button onClick={()=>go("/category/medical")}>의료·건강 분류 둘러보기</button></div>}
      <p className="hh-note">업체·가격·평점은 저장된 원문 자료이며, 실제 신청 전 원문에서 다시 확인해야 합니다.</p>
    </section>
    <section className="home-section hh-category-guide"><div className="section-heading"><div><small>24 CATEGORIES</small><h2>필요한 일을 한 곳에서</h2></div></div><div className="hh-guide-list">{CATEGORY_GROUPS.filter(c=>["realestate","community","business","public","shops","jobs"].includes(c.id)).map(config=><button key={config.id} onClick={()=>go(`/category/${config.id}`)}><span><CategoryIcon name={config.icon} size={21}/></span><b>{config.name}</b><small>{config.subcategories.slice(0,3).join(" · ")}</small><ChevronRight size={17}/></button>)}</div></section>
  </>;
}


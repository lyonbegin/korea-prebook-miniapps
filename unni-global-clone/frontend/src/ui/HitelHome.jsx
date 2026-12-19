import React, { useEffect, useRef, useState } from "react";
import {
  Menu, Search, Heart, MapPin, Bell, ChevronDown, ChevronRight, ChevronLeft,
  Home, Sparkles, UserRound, X, Star, Check, Stethoscope, Scissors, Utensils,
  ShoppingBag, GraduationCap, MoonStar, Scale, Baby, HeartHandshake, SprayCan,
  Wrench, Truck, Building2, Car, PawPrint, Dumbbell, Plane, Camera, Monitor,
  Sprout, Users, Landmark, Store, BriefcaseBusiness, LayoutGrid, Clock, SlidersHorizontal
} from "lucide-react";
import "pretendard/dist/web/variable/pretendardvariable.css";
import "./hitel-home.css";

const groups = [
  ["의료·건강", Stethoscope, "내과 피부과 병원 검진 치과 약국"],
  ["헤어·뷰티", Scissors, "미용실 커트 펌 네일 피부관리"],
  ["맛집·카페", Utensils, "음식점 식당 베이커리 포장"],
  ["교육·과외", GraduationCap, "학원 수학 영어 입시"],
  ["일자리", BriefcaseBusiness, "단기 알바 근무 재택"],
  ["아이돌봄", Baby, "등하원 베이비시터"],
  ["요양·간병", HeartHandshake, "병원동행 어르신 방문요양"],
  ["운세·사주", MoonStar, "타로 신점 궁합"],
  ["전문상담", Scale, "법률 세무 노무"],
  ["동네매장", ShoppingBag, "편의점 꽃집 마트"],
  ["청소·가사", SprayCan, "입주 가사도우미"],
  ["생활수리", Wrench, "인테리어 배관 설치"],
  ["이사·운송", Truck, "용달 물류"],
  ["부동산", Building2, "전세 매매 월세"],
  ["자동차", Car, "정비 세차 렌터카"],
  ["반려동물", PawPrint, "산책 펫시터"],
  ["운동·레저", Dumbbell, "헬스 필라테스"],
  ["여행·숙박", Plane, "호텔 관광"],
  ["행사·촬영", Camera, "웨딩 사진"],
  ["디지털", Monitor, "영상편집 온라인"],
  ["제조·농촌", Sprout, "가공 농장 체험"],
  ["동네생활", Users, "모임 중고거래"],
  ["공공·지역", Landmark, "민원 선거 간담회"],
  ["창업·사업", Store, "장비 대여 창업지원"]
];
const regions = ["전체 지역","강남구","서초구","송파구"];
// Static preview catalog. No booking or account requests on this page.
const offers = [
  [1,1,"오후의 살롱","디자이너 커트 & 두피 케어","32,000원","4.9","1560066984-138dadb4c035","오늘 14:30"],
  [2,1,"포레 키친","제철 채소와 곡물 브런치","15,000원","4.8","1512621776951-a57141f2eefd","오늘 12:30"],
  [0,2,"봄 피부과","피부 고민 일대일 방문 상담","비용 문의","4.9","1551076805-e1869033e561","오늘 16:00"],
  [15,3,"산책 친구","반려견 단독 산책 30분","18,000원","4.9","1548199973-03cce0bbc87b","오늘 17:00"],
  [1,2,"온결 스파","아로마 릴랙싱 케어 60분","68,000원","4.8","1540555700478-4be289fbecef","내일 11:00"],
  [2,3,"모닝 테이블","창가 테이블 2인 디너","58,000원","4.9","1559339352-11d035aa65de","오늘 18:30"],
  [3,1,"리브 어학원","영어 회화 소그룹 체험 수업","체험 무료","4.8","1509062522246-3755977927d7","내일 10:00"],
  [4,2,"데일리 커피","오후 카페 보조 · 3시간","시급 14,000원","","1495474472287-4d71bcdd2085","내일 14:00"]
].map(([category,region,name,title,price,rating,photo,time])=>({category,region,name,title,price,rating,photo,time}));
const slides = [
  [4,"이달의 뷰티","나를 위한 한 시간","가까운 곳에서 만나는 스파와 피부 관리"],
  [5,"오늘의 맛집","저녁 약속, 어디로 갈까요?","분위기 좋은 곳을 미리 찾아보세요"],
  [3,"반려생활","함께 걷는 즐거움","우리 동네 산책 친구를 만나 보세요"]
];
const imageURL = photo => 'https://images.unsplash.com/photo-'+photo+'?auto=format&fit=crop&w=960&q=82';
function readLikes(){
  try {
    const ids=JSON.parse(localStorage.getItem('hitel:likes') || '[]');
    return Array.isArray(ids) ? ids.filter(id=>offers.some(o=>o.photo===id)) : [];
  } catch {return [];}
}
export default function HitelHome(){
  const [panel,setPanel]=useState('');
  const [slide,setSlide]=useState(0);
  const [region,setRegion]=useState(0);
  const [category,setCategory]=useState(null);
  const [q,setQ]=useState('');
  const [onlyToday,setToday]=useState(false);
  const [likes,setLikes]=useState(readLikes);
  const [selected,setSelected]=useState(null);
  const dialog=useRef(null);
  const touch=useRef(null);
  const suppressClick=useRef(false);
  useEffect(()=>{
    if(panel) dialog.current.showModal();
    else dialog.current.close();
  },[panel]);
  function toggle(id){
    const next=likes.includes(id)?likes.filter(x=>x!==id):[...likes,id];
    setLikes(next);
    try {localStorage.setItem('hitel:likes',JSON.stringify(next));} catch { /* Session only */ }
  }
  function choose(i){
    setCategory(i);setPanel('');setQ('');setToday(false);
    window.scrollTo(0,0);
  }
  function open(o){setSelected(o);setPanel('서비스 정보');}
  const term=q.trim().toLowerCase();
  const matches=i=>(groups[i][0]+' '+groups[i][2]).toLowerCase().includes(term);
  const results=offers.filter(o=>(!region||region===o.region)&&
    (category===null||category===o.category)&&(!onlyToday||o.time.startsWith('오늘'))&&
    (matches(o.category)||(o.name+' '+o.title).toLowerCase().includes(term)));
  const [promo,label,title,description]=slides[slide];
  const move=by=>setSlide(i=>(i+by+slides.length)%slides.length);
  const tile=(i)=>{
    const [name,Icon]=groups[i];
    return <button key={name} aria-pressed={category===i} onClick={()=>choose(category===i?null:i)}>
      <span className={'source-category-icon hue-'+i%5}><Icon size={25} strokeWidth={1.85}/></span>{name}
    </button>;
  };
  const reset=()=>{setRegion(0);choose(null);};
  const filtered=category!==null||term||region||onlyToday;
  return <div className="app-background hitel"><div className="app-shell">
    <header className="app-header"><div className="header-row">
      <button className="icon-button" aria-label="설정 메뉴" onClick={()=>setPanel('설정')}><Menu/></button>
      <button className="source-uni-logo" onClick={reset}><span className="source-logo-mark">◢</span><b>HITEL</b></button>
      <div className="header-spacer"/>
      <button className="source-region" onClick={()=>setPanel('지역 선택')}>{regions[region]}<ChevronDown size={15}/></button>
      <button className="icon-button" aria-label="관심 목록" onClick={()=>setPanel('관심 목록')}><Heart fill={likes.length?'#ff6945':'none'}/></button>
      <button className="icon-button" aria-label="알림" onClick={()=>setPanel('알림')}><Bell/></button>
    </div></header>
    <main className="app-content">
      <div className="hero-search source-search"><label><Search size={21}/><input aria-label="통합검색" placeholder="서비스, 업체, 일자리를 검색해 보세요" value={q} onChange={e=>{setQ(e.target.value);setCategory(null);}}/>
        {q&&<button aria-label="검색어 지우기" onClick={()=>setQ('')}><X size={18}/></button>}
      </label></div>
      <div className="hh-grid">{groups.slice(0,9).map((_,i)=>tile(i))}
        <button onClick={()=>setPanel('전체 카테고리')}><span className="source-category-icon"><LayoutGrid size={24}/></span>전체보기</button>
      </div>
      {!filtered&&<section className="source-home-promotions" aria-label="추천 기획전">
        <div className="source-promo-card" onTouchStart={e=>{touch.current=e.touches[0].clientX;suppressClick.current=false;}}
          onTouchEnd={e=>{const dx=e.changedTouches[0].clientX-touch.current;if(Math.abs(dx)>45){move(dx<0?1:-1);suppressClick.current=true;}}}>
          <button className="source-promo-action" onClick={()=>{if(!suppressClick.current)open(offers[promo]);suppressClick.current=false;}} onPointerDown={()=>{suppressClick.current=false;}}>
            <img src={imageURL(offers[promo].photo)} alt=""/>
            <span className="hh-copy"><small>{label}</small><strong>{title}</strong>{description}</span>
          </button>
          <span className="source-promo-position">{slide+1} / {slides.length}</span>
        </div>
        <button aria-label="이전 배너" className="source-promo-prev" onClick={()=>move(-1)}><ChevronLeft size={18}/></button>
        <button aria-label="다음 배너" className="source-promo-next" onClick={()=>move(1)}><ChevronRight size={18}/></button>
      </section>}
      <section className="home-section original-home-deals">
        <div className="section-heading"><h2>{term?'검색 결과':category!==null?groups[category][0]:region?regions[region]+' 추천': '지금 인기 있는 서비스'}</h2>
          <button aria-pressed={onlyToday} onClick={()=>setToday(!onlyToday)}><Clock size={14}/>오늘 가능</button></div>
        {filtered&&<div className="hh-summary">{results.length}개 서비스 <button onClick={reset}>조건 초기화</button></div>}
        {category!==null&&<p className="hh-topics">{groups[category][2].split(" ").join(" · ")}</p>}
        {term&&<div className="hh-tags">{groups.map(([name],i)=>matches(i)&&<button key={name} onClick={()=>choose(i)}>{name}</button>)}</div>}
        {!results.length&&<p className="hh-empty">현재 조건에 맞는 예시 서비스가 없습니다.</p>}
        <div className="offer-grid">{results.map(o=><article className="offer-card" key={o.photo}>
          <button className="hh-open" onClick={()=>open(o)}>
            <span className="offer-media"><img src={imageURL(o.photo)} alt="" loading="lazy"/><small>{o.time}</small></span>
            <span className="offer-info"><span className="offer-subtitle">{regions[o.region]} · {o.name}</span>
              <span className="offer-title">{o.title}</span><span className="offer-price-line"><b>{o.price}</b>{o.rating&&<span><Star size={13} fill="currentColor"/>{o.rating}</span>}</span>
            </span>
          </button>
          <button className="hh-heart" aria-label={o.name+' 관심등록'} aria-pressed={likes.includes(o.photo)} onClick={()=>toggle(o.photo)}><Heart size={21} fill={likes.includes(o.photo)?'#ff603b':'#0003'}/></button>
        </article>)}</div>
        <p className="hh-note">화면 확인용 예시입니다. 업체·가격·평점·시간은 가상 정보입니다.</p>
      </section>
    </main>
    <nav className="source-global-bottom" aria-label="하단 메뉴">
      <button className="active" onClick={reset}><Home size={23}/>홈</button>
      <button className="hh-ai" onClick={()=>setPanel('AI 상담')}><span><Sparkles size={24}/></span>AI 상담</button>
      <button onClick={()=>setPanel('MY')}><UserRound size={24}/>MY</button>
    </nav>
    <dialog ref={dialog} aria-label={panel||'홈 메뉴'} className={panel==='설정'?'hh-drawer':''} onCancel={()=>setPanel('')} onClick={e=>{if(e.target===dialog.current)setPanel('');}}>
      <div className="hh-panel"><div className="section-heading"><h2>{panel}</h2><button aria-label="닫기" onClick={()=>setPanel('')}><X/></button></div>
        {panel==='전체 카테고리'&&<div className="hh-grid">{groups.map((_,i)=>tile(i))}</div>}
        {panel==='지역 선택'&&regions.map((r,i)=><button className="hh-row" key={r} onClick={()=>{setRegion(i);setPanel('');}}>{r}{region===i&&<Check size={18}/>}</button>)}
        {panel==='설정'&&<><button className="hh-row" onClick={()=>setPanel('지역 선택')}><MapPin size={19}/>지역 설정 · {regions[region]} <ChevronRight size={18}/></button><button className="hh-row" onClick={reset}><SlidersHorizontal size={19}/>홈 검색 조건 초기화</button><p>계정과 외부 서비스 연결은 준비 중입니다.</p></>}
        {panel==='알림'&&<p>새로운 알림이 없습니다.</p>}
        {panel==='관심 목록'&&(!likes.length?<p>하트를 눌러 관심 서비스를 저장해 보세요.</p>:offers.filter(o=>likes.includes(o.photo)).map(o=><button className="hh-row" key={o.photo} onClick={()=>open(o)}>{o.title}<ChevronRight size={18}/></button>))}
        {panel==='서비스 정보'&&selected&&<><b>{selected.title}</b><p>{selected.name} · {regions[selected.region]} · {selected.time}</p><p>{selected.price} · 예시 정보</p><button className="hh-row" onClick={()=>toggle(selected.photo)}>{likes.includes(selected.photo)?'관심 해제':'관심 등록'}<Heart size={19}/></button></>}
        {panel==='AI 상담'&&<p>AI 에이전트 연결을 준비하고 있습니다.</p>}
        {panel==='MY'&&<p>예약·일정·상담 결과를 한곳에서 확인하는 공간을 준비하고 있습니다.</p>}
      </div>
    </dialog>
  </div></div>;
}

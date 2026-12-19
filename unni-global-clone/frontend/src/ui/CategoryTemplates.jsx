import React,{useEffect,useMemo,useState} from "react";
import {ArrowLeft,ChevronRight,Clock,ExternalLink,Heart,MapPin,Search,Share2,SlidersHorizontal,Star,Trash2,X} from "lucide-react";
import {CATEGORY_GROUPS,getCategory,matchesRegion,serviceType} from "../lib/categoryConfig";
import {aiRoute,bookingRoute,categoryImage,contextFrom} from "../lib/platformContext";
import {isLiked,readActions,readLikes,removeAction,saveActionDraft,toggleLike} from "../lib/platformStore";
import CategoryIcon from "./CategoryIcon";
import {PromoCarousel} from "./HitelHome";

const paramsOf=route=>new URLSearchParams(route.split("?")[1]||"");
const pathOf=route=>route.split("?")[0];
const short=(value,length=90)=>String(value||"").length>length?String(value).slice(0,length-1)+"…":String(value||"");
const actual=(item,kind,categoryId)=>({...item,kind,categoryId,id:String(item.id||item.path.split("/").pop())});
function servicesFor(config,data){return config.id==="medical"?(data?.events||[]).map(item=>actual(item,"service",config.id)):config.subcategories.map((_,index)=>({...serviceType(config,index),image:categoryImage(config.id)}));}
function providersFor(config,data){return config.id==="medical"?(data?.hospitals||[]).map(item=>actual(item,"provider",config.id)):[];}
function expertsFor(config,data){return config.id==="medical"?(data?.doctors||[]).map(item=>actual(item,"expert",config.id)):[];}
function findItem(config,data,kind,key){
  const list=kind==="service"?servicesFor(config,data):kind==="provider"?providersFor(config,data):expertsFor(config,data);
  return list.find(item=>item.id===key||item.path===key||item.path.endsWith("/"+key));
}
function Heading({eyebrow,title,more,onMore}){return <div className="section-heading"><div>{eyebrow&&<small>{eyebrow}</small>}<h2>{title}</h2></div>{more&&<button onClick={onMore}>{more}<ChevronRight size={16}/></button>}</div>;}
function Blank({title,detail,action,onAction}){return <div className="hp-blank"><Search size={27}/><h3>{title}</h3><p>{detail}</p>{action&&<button onClick={onAction}>{action}<ChevronRight size={16}/></button>}</div>;}
function DataNote({medical,snapshotAt}){return <p className="hp-data-note">{medical?`저장된 공개 자료${snapshotAt?" · "+new Date(snapshotAt).toLocaleDateString("ko-KR"):""} · 실시간 가격·예약 정보가 아닙니다.`:"현재 카테고리 분류와 화면 흐름을 제공합니다. 실제 업체·가격·후기 자료는 아직 연결되지 않았습니다."}</p>;}
function CommonActionBar({config,item={},go,option="",price="",source=""}){const context=contextFrom(config,item,{option,price,source:source||item.path||`/category/${config.id}`});return <div className="hp-sticky-actions hp-common-actions"><button onClick={()=>go(aiRoute(context))}>상담하기</button><button className="primary" onClick={()=>go(bookingRoute(context))}>예약하기</button></div>;}
function consultCategory(config,go,item={}){return aiRoute(contextFrom(config,item,{source:item.path||`/category/${config.id}`}));}

function LikeButton({item,onChange}){const[liked,setLiked]=useState(()=>isLiked(item.path));useEffect(()=>setLiked(isLiked(item.path)),[item.path]);return <button className="hp-icon-action" aria-label={item.title+" 관심등록"} aria-pressed={liked} onClick={()=>{setLiked(toggleLike(item));onChange?.();}}><Heart size={19} fill={liked?"#fa5a33":"none"}/></button>;}
function ServiceCard({item,go,onCompare,compared=false,onChange}){
  return <article className="hp-service-card">
    <button className="hp-service-main" onClick={()=>go(item.path)}>
      <span className="hp-service-media">{item.image?<img src={item.image} alt="" loading="lazy"/>:<span><CategoryIcon name={getCategory(item.categoryId).icon} size={30}/></span>}</span>
      <span className="hp-service-copy"><small>{item.kind==="type"?item.summary:short(item.summary||item.providerName,72)}</small><b>{item.title}</b><span>{item.kind==="type"?item.providerName:item.providerName||""}</span><span className="hp-service-price">{item.price?<strong>{item.price}</strong>:<em>{item.kind==="type"?"업체·가격 자료 연결 전":"가격 정보 없음"}</em>}{item.rating&&<i><Star size={13} fill="currentColor"/>{item.rating}{item.reviewCount&&` (${item.reviewCount})`}</i>}</span></span>
    </button>
    <div className="hp-card-actions">{onCompare&&<button aria-pressed={compared} onClick={()=>onCompare(item)}>{compared?"비교 해제":"비교"}</button>}<LikeButton item={item} onChange={onChange}/><button onClick={()=>go(item.path)}>상세<ChevronRight size={14}/></button></div>
  </article>;
}
function CategoryTile({config,index,onClick}){return <button onClick={onClick}><span className={`source-category-icon hue-${index%5}`}><CategoryIcon name={config.icon}/></span>{config.name}</button>;}

function CategoryHome({config,data,go}){
  const services=servicesFor(config,data),providers=providersFor(config,data),experts=expertsFor(config,data),medical=config.id==="medical";
  const real=medical?services:services.slice(0,4);
  return <div className="hp-page hp-category-home">
    <div className="hp-category-intro"><span className="source-category-icon"><CategoryIcon name={config.icon} size={29}/></span><div><small>{config.offering} · {config.provider} · {config.expert}</small><h1>{config.name}</h1><p>{config.subcategories.length}개 세부 분류에서 필요한 {config.offering}을 찾아보세요.</p></div></div>
    {!medical&&<div className="hp-category-hero"><img src={categoryImage(config.id)} alt={config.name+" 대표 이미지"}/><div><small>HITEL {config.name}</small><b>{config.subcategories.slice(0,3).join(" · ")}</b><span>실제 서비스와 제공처를 같은 상세 구조로 비교하세요.</span></div></div>}
    <button className="hp-search-entry" onClick={()=>go("/platform/search?category="+config.id)}><Search size={19}/>{config.name}에서 검색<ChevronRight size={17}/></button>
    <div className="hh-grid hp-subcategory-grid">{config.subcategories.slice(0,14).map((name,index)=><button key={name} onClick={()=>go(`/category/${config.id}/list?tab=services&sub=${index}`)}><span className={`source-category-icon hue-${index%5}`}><span>{String(index+1).padStart(2,"0")}</span></span>{name}</button>)}{config.subcategories.length>14&&<button onClick={()=>go(`/category/${config.id}/list?tab=services`)}><span className="source-category-icon"><SlidersHorizontal size={22}/></span>전체보기</button>}</div>
    {medical&&<PromoCarousel slides={data?.homeBanners||[]} go={go}/>}<DataNote medical={medical} snapshotAt={data?.snapshotAt}/>
    <div className="hp-quick-links"><button onClick={()=>go(`/category/${config.id}/list?tab=services`)}>{config.offering}<ChevronRight size={16}/></button>{config.features.provider&&<button onClick={()=>go(`/category/${config.id}/list?tab=providers`)}>{config.provider}<ChevronRight size={16}/></button>}<button onClick={()=>go(`/category/${config.id}/compare`)}>비교하기<ChevronRight size={16}/></button><button onClick={()=>go(`/category/${config.id}/action`)}>예약하기<ChevronRight size={16}/></button></div>
    <section className="home-section"><Heading eyebrow={medical?"SAVED PUBLIC CATALOG":"SERVICE TYPES"} title={medical?"지금 이용 가능한 서비스":"세부 서비스 유형"} more="전체보기" onMore={()=>go(`/category/${config.id}/list?tab=services`)}/>
      {real.length?<div className="hp-card-list">{real.slice(0,6).map(item=><ServiceCard key={item.path} item={item} go={go} onCompare={selected=>go(`/category/${config.id}/compare?items=${selected.id}`)}/>)}</div>:<Blank title="등록된 서비스가 없습니다" detail="실제 공개 자료가 연결되면 이 영역에 표시됩니다."/>}
    </section>
    {config.features.provider&&<section className="home-section"><Heading eyebrow="PROVIDERS" title={config.features.region?"내 주변 추천 "+config.provider:config.provider+" 찾기"} more="전체보기" onMore={()=>go(`/category/${config.id}/list?tab=providers`)}/>{providers.length?<div className="hp-card-list">{providers.slice(0,4).map(item=><ServiceCard key={item.path} item={item} go={go}/>)}</div>:<Blank title={`${config.provider} 자료 연결 전`} detail="지역과 업체 정보가 확인된 후 목록을 제공합니다." action="상세 화면 구성 보기" onAction={()=>go(`/category/${config.id}/provider/preview`)}/>}</section>}
    {config.features.expert&&<section className="home-section"><Heading eyebrow="PEOPLE" title={`추천 ${config.expert}`} more="전체보기" onMore={()=>go(`/category/${config.id}/list?tab=experts`)}/>{experts.length?<div className="hp-card-list">{experts.slice(0,4).map(item=><ServiceCard key={item.path} item={item} go={go}/>)}</div>:<Blank title={`${config.expert} 자료 연결 전`} detail="경력·자격·일정은 확인된 공개 정보만 표시합니다." action="상세 화면 구성 보기" onAction={()=>go(`/category/${config.id}/expert/preview`)}/>}</section>}
    {config.features.reviews&&<section className="home-section"><Heading eyebrow="REVIEWS" title="실제 이용 후기" more="후기 화면" onMore={()=>go(`/category/${config.id}/reviews`)}/><Blank title="후기 본문을 확인할 수 없습니다" detail="평점과 후기 수만으로 후기 본문을 대체하지 않습니다." action="후기 기준 보기" onAction={()=>go(`/category/${config.id}/reviews`)}/></section>}
  </div>;
}

function CategoryList({config,data,go,route,region,onRegion}){
  const params=paramsOf(route),initialTab=params.get("tab")||"all",[tab,setTab]=useState(initialTab),[selected,setSelected]=useState([]),[sort,setSort]=useState("recommended"),[version,setVersion]=useState(0),[notice,setNotice]=useState("");
  const sub=params.has("sub")?Number(params.get("sub")):null,q=params.get("q")||"";
  useEffect(()=>{setTab(initialTab);setSelected([]);},[route]);
  const allServices=servicesFor(config,data),allProviders=providersFor(config,data),allExperts=expertsFor(config,data);
  const filterItems=(items,kind)=>items.filter(item=>{
    if(kind==="service"&&item.kind==="type"&&sub!==null&&item.typeIndex!==sub)return false;
    if(q&&!(item.title+" "+item.summary+" "+config.name).toLowerCase().includes(q.toLowerCase()))return false;
    if(config.id==="medical"&&!matchesRegion(item,region))return false;
    return true;
  }).sort((a,b)=>sort==="price"?(parseFloat(String(a.price).replace(/[^0-9.]/g,""))||Infinity)-(parseFloat(String(b.price).replace(/[^0-9.]/g,""))||Infinity):sort==="rating"?(Number(b.rating)||0)-(Number(a.rating)||0):0);
  const services=filterItems(allServices,"service"),providers=filterItems(allProviders,"provider"),experts=filterItems(allExperts,"expert");
  const chooseTab=value=>{if(value==="reviews"){go(`/category/${config.id}/reviews`);return;}const next=new URLSearchParams(params);next.set("tab",value);go(`/category/${config.id}/list?${next}`);};
  const compare=item=>{if(selected.includes(item.id)){setSelected(selected.filter(id=>id!==item.id));setNotice("");return;}if(selected.length>=3){setNotice("비교는 최대 3개까지 선택할 수 있습니다. 먼저 선택한 항목을 해제해 주세요.");return;}setSelected([...selected,item.id]);setNotice("");};
  const cards=(items,kind)=>items.length?<div className="hp-card-list">{items.map(item=><ServiceCard key={item.path} item={item} go={go} compared={selected.includes(item.id)} onCompare={kind==="service"?compare:null} onChange={()=>setVersion(v=>v+1)}/>)}</div>:<Blank title={kind==="service"?"조건에 맞는 서비스가 없습니다":`${kind==="provider"?config.provider:config.expert} 자료가 없습니다`} detail={config.id==="medical"?"저장된 공개 자료에서 현재 조건에 맞는 항목을 찾지 못했습니다.":"실제 자료가 연결되기 전까지 빈 상태로 유지합니다."} action={kind!=="service"?"상세 화면 구성 보기":null} onAction={()=>go(`/category/${config.id}/${kind}/preview`)}/>;
  return <div className="hp-page hp-list-page" data-version={version}>
    <div className="hp-list-heading"><div><small>{config.name}</small><h1>{sub!==null?config.subcategories[sub]:q||config.offering+" 찾기"}</h1></div><button onClick={()=>go(`/category/${config.id}/compare${selected.length?"?items="+selected.join(","):""}`)}>비교함 {selected.length}/3</button></div>
    <div className="hp-tabs">{[["all","전체"],["services",config.offering],...(config.features.provider?[["providers",config.provider]]:[]),...(config.features.expert?[["experts",config.expert]]:[]),...(config.features.reviews?[["reviews","후기"]]:[])].map(([value,label])=><button key={value} className={tab===value?"active":""} onClick={()=>chooseTab(value)}>{label}</button>)}</div>
    <div className="hp-filter-row"><button onClick={onRegion}><MapPin size={15}/>{region}</button><label><SlidersHorizontal size={15}/><select aria-label="정렬" value={sort} onChange={event=>setSort(event.target.value)}><option value="recommended">추천순</option><option value="price">가격 낮은 순</option><option value="rating">평점 높은 순</option></select></label></div>
    <div className="category-scroll hp-subfilters"><button className={sub===null?"active":""} onClick={()=>go(`/category/${config.id}/list?tab=${tab}`)}>전체</button>{config.subcategories.map((name,index)=><button key={name} className={sub===index?"active":""} onClick={()=>go(`/category/${config.id}/list?tab=services&sub=${index}`)}>{name}</button>)}</div>
    <DataNote medical={config.id==="medical"} snapshotAt={data?.snapshotAt}/>{notice&&<p className="hp-inline-notice" role="status">{notice}</p>}
    {(tab==="all"||tab==="services")&&<section><Heading title={config.offering+" "+services.length+"건"}/>{cards(services,"service")}</section>}
    {(tab==="all"||tab==="providers")&&config.features.provider&&<section><Heading title={config.provider+" "+providers.length+"건"}/>{cards(providers,"provider")}</section>}
    {(tab==="all"||tab==="experts")&&config.features.expert&&<section><Heading title={config.expert+" "+experts.length+"건"}/>{cards(experts,"expert")}</section>}
    {selected.length>0&&<div className="hp-compare-bar"><span>{selected.length}개 선택</span><button onClick={()=>go(`/category/${config.id}/compare?items=${selected.join(",")}`)}>선택한 항목 비교하기</button><button aria-label="비교 선택 초기화" onClick={()=>setSelected([])}><X size={17}/></button></div>}
  </div>;
}

function ServiceDetail({config,data,go,route}){
  const key=pathOf(route).split("/").pop(),found=findItem(config,data,"service",key),item=found||{...serviceType(config,Number(key)||0),image:categoryImage(config.id)},[version,setVersion]=useState(0),[shared,setShared]=useState(false),[selected,setSelected]=useState(0);
  const typeOnly=item.kind==="type",options=(typeOnly?config.compare.slice(0,4):[item.title]).map((label,index)=>({title:index===0?item.title:label,description:index===0?"기본 제공 범위와 실제 가격은 제공처에서 확인합니다.":label+" 조건과 추가 비용을 제공처에서 확인합니다.",price:index===0?item.price:""}));
  const current=options[selected]||options[0],jump=id=>document.getElementById(id)?.scrollIntoView({block:"start",behavior:"smooth"});
  async function share(){try{if(navigator.share)await navigator.share({title:item.title,url:location.href});else{await navigator.clipboard.writeText(location.href);setShared(true);}}catch{/* Cancelled native share. */}}
  return <div className="hp-page hp-detail-page hp-unni-detail" data-version={version}>
    <div className="hp-detail-media"><img src={item.image||categoryImage(config.id)} alt={item.title+" 대표 이미지"}/><span className="hp-media-label">{config.name} 대표 이미지</span></div>
    <div className="hp-detail-title"><div><small>{config.name.toUpperCase()} · {config.offering}</small><h1>{item.title}</h1>{item.rating?<p className="hp-rating-line"><Star size={16} fill="currentColor"/>{item.rating} · {item.reviewCount||0}개 후기</p>:<p>{config.subcategories.slice(0,4).join(" · ")}</p>}</div><LikeButton item={item} onChange={()=>setVersion(v=>v+1)}/><button className="hp-icon-action" aria-label="공유" onClick={share}><Share2 size={19}/></button></div>
    {shared&&<p className="hp-inline-success">현재 화면 주소를 복사했습니다.</p>}
    <div className="hp-provider-summary"><button onClick={()=>go(`/category/${config.id}/provider/preview`)}><b>{item.providerName||config.provider+" 선택 전"}</b><span>{config.features.region?"지역·주소·운영시간 확인":"제공 방식·일정 확인"}</span><ChevronRight size={19}/></button>{config.features.expert&&<button onClick={()=>go(`/category/${config.id}/expert/preview`)}><b>{config.expert} 선택</b><span>경력·전문분야·포트폴리오</span><ChevronRight size={19}/></button>}</div>
    <section className="hp-selected-option"><div><small>OPTION {selected+1}</small><h2>{current.title}</h2><p>{current.description}</p></div><strong>{current.price||"제공처 가격 확인"}</strong><button onClick={()=>jump("hp-options")}>모든 옵션 보기</button></section>
    <DataNote medical={config.id==="medical"} snapshotAt={data?.snapshotAt}/>
    <div className="hp-detail-tabs"><button onClick={()=>jump("hp-reviews")}>후기</button><button onClick={()=>jump("hp-description")}>정보</button><button onClick={()=>jump("hp-options")}>옵션</button><button onClick={()=>jump("hp-conditions")}>상세</button><button onClick={()=>jump("hp-provider")}>업체</button></div>
    <section id="hp-reviews" className="hp-detail-section"><Heading title="실제 이용 후기" more="후기 전체" onMore={()=>go(`/category/${config.id}/reviews?item=${item.id}`)}/>{item.rating&&<p className="hp-rating-large"><Star size={20} fill="currentColor"/>{item.rating}<span>{item.reviewCount||0}개</span></p>}<p>평점·후기 수와 실제 후기 본문을 구분합니다. 확인된 후기가 없으면 가상의 후기를 만들지 않습니다.</p></section>
    <section id="hp-description" className="hp-detail-section"><Heading title="서비스 정보"/><p>{typeOnly?`${item.title}은 ${config.name}에서 제공하는 ${config.offering}의 세부 유형입니다. 강남언니 시술 상세와 같은 순서로 실제 이미지·옵션·가격·제공처·담당자 정보를 연결합니다.`:item.summary||"저장된 상세 설명이 없습니다."}</p><div className="hp-info-grid">{config.details.slice(0,4).map(field=><div key={field}><b>{field}</b><span>제공처 확인 정보</span></div>)}</div></section>
    <section id="hp-options" className="hp-detail-section"><Heading title={"가격·서비스 옵션 "+options.length+"개"}/><div className="hp-option-list">{options.map((option,index)=><button key={option.title+index} className={selected===index?"active":""} onClick={()=>setSelected(index)}><span className="option-radio"/><span><b>{option.title}</b><small>{option.description}</small><strong>{option.price||"제공처 확인"}</strong></span></button>)}</div></section>
    <section id="hp-conditions" className="hp-detail-section"><Heading title="상세 이미지 및 이용 안내"/><img className="hp-detail-wide-image" src={categoryImage(config.id)} alt={config.name+" 서비스 참고 이미지"}/><dl>{config.details.map((field,index)=><div key={field}><dt>{field}</dt><dd>{!typeOnly&&index===2&&item.price?item.price:"실제 제공처의 확인된 정보가 필요합니다"}</dd></div>)}</dl></section>
    <section id="hp-provider" className="hp-detail-section"><Heading title={config.provider}/><div className="hp-provider-card"><img src={categoryImage(config.id)} alt=""/><div><b>{item.providerName||config.provider+" 선택 전"}</b><span>주소 · 운영시간 · 지도 · 편의정보</span><button onClick={()=>go(`/category/${config.id}/provider/preview`)}>{config.provider} 상세 보기<ChevronRight size={15}/></button></div></div></section>
    {config.features.expert&&<section id="hp-people" className="hp-detail-section"><Heading title={config.expert}/><p>경력·자격·전문분야·포트폴리오·예약 가능 시간을 같은 상세 구조로 연결합니다.</p><button className="hp-outline-button" onClick={()=>go(`/category/${config.id}/expert/preview`)}>{config.expert} 상세 보기<ChevronRight size={16}/></button></section>}
    <section className="hp-detail-section"><Heading title="관련 서비스"/><div className="hp-related">{servicesFor(config,data).filter(other=>other.id!==item.id).slice(0,6).map(other=><button key={other.id} onClick={()=>go(other.kind==="type"?other.path:`/category/${config.id}/service/${other.id}`)}>{other.title}<ChevronRight size={14}/></button>)}</div></section>
    <CommonActionBar config={config} item={item} go={go} option={current.title} price={current.price||item.price} source={item.path}/>
  </div>;
}

function ProfileDetail({config,data,go,route,kind}){
  const key=pathOf(route).split("/").pop(),preview=key==="preview",item=findItem(config,data,kind,key),title=preview?`${kind==="provider"?config.provider:config.expert} 상세 구성`:item?.title||"등록 정보 없음";
  const fields=kind==="provider"?["소개",`대표 ${config.offering}`,`${config.expert} 소개`,"전체 가격표","시설 및 편의정보","실제 이용 후기","위치 및 교통정보"]:["자기소개","경력 및 자격",`전문 ${config.offering}`,...(config.features.portfolio?["포트폴리오"]:[]),"이용 가능 시간","상담 및 서비스 가격","후기"];
  return <div className="hp-page hp-detail-page"><div className="hp-profile-head"><span>{item?.image?<img src={item.image} alt=""/>:<CategoryIcon name={config.icon} size={42}/>}</span><div><small>{preview?"화면 구성 안내":config.name}</small><h1>{title}</h1><p>{item?.summary||`실제 ${kind==="provider"?config.provider:config.expert} 자료가 연결되지 않았습니다.`}</p></div></div>
    <DataNote medical={config.id==="medical"&&!preview} snapshotAt={data?.snapshotAt}/><section className="hp-detail-section"><dl>{fields.map(field=><div key={field}><dt>{field}</dt><dd>{item&&field==="소개"?item.summary||"확인 필요":"등록된 확인 자료 없음"}</dd></div>)}</dl></section>
    <div className="hp-info-box">이 화면은 실제 업체나 인물을 의미하지 않습니다. 자료가 없는 상태에서 가상의 사진·경력·후기를 대신 넣지 않습니다.</div>
    <CommonActionBar config={config} item={item||{title:title,path:`/category/${config.id}/${kind}/${key}`}} go={go} source={item?.path||`/category/${config.id}`}/>
  </div>;
}

function comparisonValue(item,field,index){
  if(!item)return "—";
  if(index===0&&item.price)return item.price;
  if(/평점/.test(field)&&item.rating)return item.rating;
  if(/거리|지역/.test(field)&&item.summary)return short(item.summary,35);
  return "확인 필요";
}
function CompareScreen({config,data,go,route}){
  const ids=(paramsOf(route).get("items")||"").split(",").filter(Boolean),all=servicesFor(config,data),items=ids.map(id=>all.find(item=>item.id===id)).filter(Boolean).slice(0,3);
  return <div className="hp-page hp-compare-page"><div className="hp-list-heading"><div><small>{config.name}</small><h1>{config.flow==="information"?"정보 비교":config.flow==="job"?"조건 비교":"가격·조건 비교"}</h1></div><button onClick={()=>go(`/category/${config.id}/list?tab=services`)}>항목 선택</button></div>
    <DataNote medical={config.id==="medical"} snapshotAt={data?.snapshotAt}/>{items.length?<><div className="hp-compare-scroll"><table className="hp-compare-table"><thead><tr><th>비교 항목</th>{items.map(item=><th key={item.id}><span>{item.title}</span><small>{item.kind==="type"?"서비스 유형":config.offering}</small></th>)}</tr></thead><tbody>{config.compare.map((field,index)=><tr key={field}><th>{field}</th>{items.map(item=><td key={item.id}>{comparisonValue(item,field,index)}</td>)}</tr>)}<tr><th>예상 총액</th>{items.map(item=><td key={item.id}>추가 비용 확인 전<br/>산정하지 않음</td>)}</tr></tbody></table></div><div className="hp-info-box">같은 단위·용량·횟수·포함 조건이 확인되지 않은 항목은 단순 금액으로 우열을 표시하지 않습니다.</div><CommonActionBar config={config} item={items[0]} go={go} source={items[0].path}/></>:<Blank title="비교할 항목을 선택해 주세요" detail="서비스 목록에서 최대 3개까지 선택할 수 있습니다. 실제 가격이 없으면 확인 필요로 표시합니다." action="서비스 선택하기" onAction={()=>go(`/category/${config.id}/list?tab=services`)}/>}</div>;
}

function ReviewsScreen({config,data,go,route}){
  const[filter,setFilter]=useState("latest"),reviews=config.id==="medical"?(data?.reviews||[]):[],itemId=paramsOf(route).get("item"),item=itemId?findItem(config,data,"service",itemId):null;
  return <div className="hp-page"><div className="hp-list-heading"><div><small>{config.name}{item?" · "+item.title:""}</small><h1>실제 이용 후기</h1></div></div><div className="hp-tabs"><button className={filter==="latest"?"active":""} onClick={()=>setFilter("latest")}>최신순</button><button className={filter==="photo"?"active":""} onClick={()=>setFilter("photo")}>사진후기</button><button className={filter==="video"?"active":""} onClick={()=>setFilter("video")}>동영상</button></div>
    {reviews.length?<div>{reviews.map(review=><article key={review.id}><b>{review.title}</b><p>{review.body}</p></article>)}</div>:<Blank title={filter==="latest"?"확인 가능한 후기 본문이 없습니다":"해당 형식의 후기가 없습니다"} detail="후기 수나 평점을 실제 후기 본문으로 대체하지 않습니다. 원문 계정이 필요한 후기는 복사하지 않습니다."/>}<DataNote medical={config.id==="medical"} snapshotAt={data?.snapshotAt}/>{item&&<button className="hp-outline-button" onClick={()=>go(item.kind==="type"?item.path:`/category/${config.id}/service/${item.id}`)}>해당 서비스 보기<ChevronRight size={16}/></button>}</div>;
}

function ActionScreen({config,data,go,route}){
  const params=paramsOf(route),itemId=params.get("item")||"0",source=params.get("source")||"",found=itemId?findItem(config,data,"service",itemId):null,item=found||{id:itemId,title:params.get("service")||config.offering,path:source||`/category/${config.id}`,price:params.get("price")||"",providerName:params.get("provider")||"",image:categoryImage(config.id)},[date,setDate]=useState(""),[time,setTime]=useState("협의"),[note,setNote]=useState(""),[saved,setSaved]=useState(null);
  const context=contextFrom(config,item,{source,provider:params.get("provider")||item.providerName,providerId:params.get("providerId")||"",expert:params.get("expert")||"",expertId:params.get("expertId")||"",option:params.get("option")||"",optionId:params.get("optionId")||"",price:params.get("price")||item.price});
  function submit(event){event.preventDefault();setSaved(saveActionDraft({categoryId:config.id,categoryName:config.name,action:"예약",title:item.title,path:context.source||item.path,date:date+(time?" "+time:""),note}));}
  return <div className="hp-page hp-action-page hp-booking-page"><div className="hp-list-heading"><div><small>{config.name}</small><h1>예약하기</h1></div></div><div className="hp-selected-action"><img src={item.image||categoryImage(config.id)} alt=""/><div><b>{item.title}</b><span>{context.provider||config.provider+" 선택 전"}</span>{context.expert&&<span>{context.expert}</span>}{context.option&&<span>{context.option}</span>}</div></div>
    <DataNote medical={config.id==="medical"&&!!found} snapshotAt={data?.snapshotAt}/><form id="booking-form" className="hp-draft-form" onSubmit={submit}><h2>예약 정보</h2><div className="hp-booking-summary"><div><span>서비스</span><b>{item.title}</b></div><div><span>옵션</span><b>{context.option||"기본 옵션 · 제공처 확인"}</b></div><div><span>가격</span><b>{context.price||"실제 가격 확인 필요"}</b></div><div><span>제공처·담당자</span><b>{context.provider||config.provider+" 선택 전"}{context.expert?" · "+context.expert:""}</b></div></div><label>희망 날짜<input type="date" value={date} onChange={event=>setDate(event.target.value)}/></label><label>희망 시간<select value={time} onChange={event=>setTime(event.target.value)}><option value="협의">제공처와 시간 협의</option><option value="오전">오전 희망</option><option value="오후">오후 희망</option><option value="저녁">저녁 희망</option></select></label><p className="hp-data-note">희망 시간은 실제 예약 가능 시간이 아닙니다. 제공처가 확인한 후에만 예약이 확정됩니다.</p><label>요청 메모<textarea maxLength={300} value={note} onChange={event=>setNote(event.target.value)} placeholder="개인정보·건강정보·계정정보는 입력하지 마세요"/></label><p>현재 정적 미리보기에서는 예약 정보를 이 브라우저에만 저장합니다. 업체에 전송되거나 예약이 접수·확정되지 않습니다.</p></form>
    {saved&&<div className="hp-save-result"><b>예약 초안을 저장했습니다.</b><p>제공처에 전송되지 않았으며 예약 신청·확정 상태가 아닙니다.</p><button onClick={()=>go("/my?tab=activity")}>MY에서 확인<ChevronRight size={16}/></button></div>}
    <div className="hp-sticky-actions hp-common-actions"><button type="button" onClick={()=>go(aiRoute(context))}>상담하기</button><button className="primary" type="submit" form="booking-form">예약하기</button></div>
  </div>;
}

export function GlobalSearch({data,go,route}){
  const initial=paramsOf(route).get("q")||"",categoryId=paramsOf(route).get("category")||"",[query,setQuery]=useState(initial),[term,setTerm]=useState(initial);
  useEffect(()=>{setQuery(initial);setTerm(initial);},[initial]);
  const categoryPool=categoryId?CATEGORY_GROUPS.filter(c=>c.id===categoryId):CATEGORY_GROUPS;
  const categories=categoryPool.filter(config=>!term||config.search.toLowerCase().includes(term.toLowerCase())),needle=term.toLowerCase();
  const offers=(data?.events||[]).filter(item=>!term||(item.title+" "+item.summary).toLowerCase().includes(needle)).slice(0,12).map(item=>actual(item,"service","medical"));
  const providers=(data?.hospitals||[]).filter(item=>!term||(item.title+" "+item.summary).toLowerCase().includes(needle)).slice(0,8).map(item=>actual(item,"provider","medical"));
  function submit(event){event.preventDefault();go("/platform/search"+(categoryId?"?category="+categoryId+"&q=":"?q=")+encodeURIComponent(query.trim()));}
  return <div className="hp-page"><form className="search-box hp-global-search" onSubmit={submit}><Search size={20}/><input autoFocus aria-label="전체 카테고리 검색" value={query} onChange={event=>setQuery(event.target.value)} placeholder="서비스·업체·일자리 검색"/>{query&&<button type="button" aria-label="검색어 지우기" onClick={()=>setQuery("")}><X size={17}/></button>}<button type="submit">검색</button></form><DataNote medical snapshotAt={data?.snapshotAt}/>
    {term&&<section><Heading title="카테고리·서비스 유형"/><div className="hp-search-category-list">{categories.map(config=>{const matches=config.subcategories.map((name,index)=>({name,index})).filter(x=>x.name.toLowerCase().includes(needle));return <div key={config.id}><button onClick={()=>go(`/category/${config.id}`)}><CategoryIcon name={config.icon} size={20}/><b>{config.name}</b><ChevronRight size={16}/></button>{matches.slice(0,6).map(x=><button key={x.name} className="sub" onClick={()=>go(`/category/${config.id}/list?tab=services&sub=${x.index}`)}>{x.name}<ChevronRight size={14}/></button>)}</div>;})}</div></section>}
    {term&&<section><Heading title="의료·건강 저장 자료"/>{offers.length?<div className="hp-card-list">{offers.map(item=><ServiceCard key={item.path} item={item} go={go}/>)}</div>:<Blank title="일치하는 저장 서비스가 없습니다" detail="검색어를 바꾸거나 카테고리 분류에서 찾아보세요."/>}{providers.length>0&&<><Heading title="병원·기관"/><div className="hp-card-list">{providers.map(item=><ServiceCard key={item.path} item={item} go={go}/>)}</div></>}</section>}
    {!term&&<Blank title="무엇을 찾고 계신가요?" detail="24개 카테고리의 세부 분류와 저장된 의료·건강 공개 자료를 함께 검색합니다."/>}
  </div>;
}

export function MyScreen({go,route}){
  const initial=paramsOf(route).get("tab")||"activity",[tab,setTab]=useState(initial),[likes,setLikes]=useState(readLikes),[actions,setActions]=useState(readActions);
  useEffect(()=>setTab(initial),[initial]);
  const choose=value=>{setTab(value);if(value==="saved")setLikes(readLikes());else setActions(readActions());};
  return <div className="hp-page hp-my-page"><div className="hp-list-heading"><div><small>이 브라우저에 저장된 기록</small><h1>MY</h1></div></div><div className="hp-tabs"><button className={tab==="activity"?"active":""} onClick={()=>choose("activity")}>진행 중인 일</button><button className={tab==="saved"?"active":""} onClick={()=>choose("saved")}>관심 항목</button></div>
    <div className="hp-my-summary"><button onClick={()=>choose("activity")}><b>{actions.length}</b><span>저장된 초안</span></button><button onClick={()=>choose("saved")}><b>{likes.length}</b><span>관심 항목</span></button><button onClick={()=>go("/inquiries")}><b>문의</b><span>기존 문의 기록</span></button></div>
    {tab==="activity"&&(actions.length?<div className="hp-action-records">{actions.map(item=><article key={item.id}><span className="hp-status">초안 · 미전송</span><h2>{item.title}</h2><p>{item.categoryName} · {item.action}</p>{item.date&&<p><Clock size={14}/>{item.date}</p>}{item.note&&<p>{item.note}</p>}<div><button onClick={()=>go(item.path)}>선택 항목 보기</button><button aria-label="초안 삭제" onClick={()=>{removeAction(item.id);setActions(readActions());}}><Trash2 size={16}/></button></div></article>)}</div>:<Blank title="진행 중인 일이 없습니다" detail="이용 방법 화면에서 저장한 초안만 이곳에 표시됩니다. 실제 접수나 확정 기록은 아닙니다." action="서비스 찾기" onAction={()=>go("/")}/>) }
    {tab==="saved"&&(likes.length?<div className="hp-saved-records">{likes.map(item=><button key={item.path} onClick={()=>go(item.path)}><Heart size={18} fill="#fa5a33"/><span><b>{item.title}</b><small>{getCategory(item.categoryId).name}</small></span><ChevronRight size={17}/></button>)}</div>:<Blank title="관심 항목이 없습니다" detail="서비스 카드의 하트를 눌러 이 브라우저에 저장해 보세요." action="서비스 찾기" onAction={()=>go("/")}/>) }
    <p className="hp-data-note">MY의 초안과 관심 항목은 현재 브라우저에만 저장됩니다. 다른 기기와 동기화되지 않으며 브라우저 데이터를 삭제하면 사라집니다.</p>
  </div>;
}

export default function CategoryTemplate({route,data,go,region,onRegion}){
  const parts=pathOf(route).split("/").filter(Boolean),config=getCategory(parts[1]),view=parts[2]||"home";
  if(view==="list")return <CategoryList config={config} data={data} go={go} route={route} region={region} onRegion={onRegion}/>;
  if(view==="service")return <ServiceDetail config={config} data={data} go={go} route={route}/>;
  if(view==="provider"||view==="expert")return <ProfileDetail config={config} data={data} go={go} route={route} kind={view}/>;
  if(view==="compare")return <CompareScreen config={config} data={data} go={go} route={route}/>;
  if(view==="reviews")return <ReviewsScreen config={config} data={data} go={go} route={route}/>;
  if(view==="action")return <ActionScreen config={config} data={data} go={go} route={route}/>;
  return <CategoryHome config={config} data={data} go={go}/>;
}

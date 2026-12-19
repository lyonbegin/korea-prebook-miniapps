import React,{useEffect,useState} from "react";
import {ArrowRight,ChevronRight,ExternalLink,Heart,MapPin,MessageCircle,Search,Share2,SlidersHorizontal,Star,Stethoscope,UsersRound,X} from "lucide-react";
import {CATEGORIES,CATEGORY_IDS,buildEventRoute,SORTS,shorten} from "../lib/sourceModel";
import taxonomy from "../lib/subcategories.json";
import {OfferCard,ClinicCard,ArticleCard,EmptyState,ImageGallery,Options,SourceLink,FilterSheet} from "./Components";
import {EventDetailV2,HospitalDetailV2,DoctorDetailV2,ArticleDetailV2} from "./DetailV2";

function SectionHeading({eyebrow,title,more,onMore}){return <div className="section-heading"><div>{eyebrow&&<small>{eyebrow}</small>}<h2>{title}</h2></div>{more&&<button onClick={onMore}>{more}<ChevronRight size={17}/></button>}</div>;}
const GLYPHS=["♧","✧","◡","◍","↗","◉","◇","♡","⌁","≋","✦","✚","☼","＋"];
function HomePromoCarousel({slides,go}){
 const[index,setIndex]=useState(slides?.length>1?1:0);
 useEffect(()=>setIndex(slides?.length>1?1:0),[slides?.[0]?.image]);
 if(!slides?.length)return null;
 const item=slides[Math.min(index,slides.length-1)];
 const media=<img src={item.image} alt={item.title||"Original UNNI promotion"} loading="eager"/>;
 return <section className="source-home-promotions" aria-label="Original promotional banners">
  {slides.length>1&&<div className="source-promo-peek source-promo-peek-left" aria-hidden="true"><img src={slides[(index+slides.length-1)%slides.length].image} alt=""/></div>}
  <div className="source-promo-card">
   {item.href?<button type="button" className="source-promo-action" onClick={()=>{const href=item.href||"";if(/^https?:\/\//i.test(href)){try{const u=new URL(href);if(u.hostname==="unni.app"){go(u.pathname.replace(/^\/us(?=\/|$)/,"")+(u.search||""));}else window.open(u.href,"_blank","noopener,noreferrer");}catch{}}else go(href.replace(/^\/us(?=\/|$)/,""));}}>{media}</button>:media}
   <div className={"source-promo-overlay"+(item.lightText?" source-promo-light":"")}>
     <div className="source-promo-overlay-top">{item.badge&&<span className="source-promo-badge">{item.badge}</span>}</div>
     <div className="source-promo-overlay-bottom">
       <h3>{item.title}</h3>
       {item.tagline&&<p>{item.tagline}</p>}
     </div>
   </div>
   <span className="source-promo-position">{index+1} / {slides.length}</span>
  </div>
  {slides.length>1&&<div className="source-promo-peek source-promo-peek-right" aria-hidden="true"><img src={slides[(index+1)%slides.length].image} alt=""/></div>}
  {slides.length>1&&<><button className="source-promo-prev" aria-label="Previous promotion" onClick={()=>setIndex(i=>(i+slides.length-1)%slides.length)}>‹</button>
    <button className="source-promo-next" aria-label="Next promotion" onClick={()=>setIndex(i=>(i+1)%slides.length)}>›</button></>}
 </section>;
}
function PublicBreachNotice(){
 const[expanded,setExpanded]=useState(false);
 const[dismissed,setDismissed]=useState(false);
 if(dismissed)return null;
 return <section className="source-breach-notice" aria-label="Official UNNI personal data notice">
   <div className="source-breach-summary">
    <div><strong>Notice of Partial Personal Data Breach</strong>
      <button type="button" aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)} className="source-breach-more">{expanded?"Hide details":"View more details"} <ChevronRight size={16}/></button>
    </div>
    <a href="https://unni.app/us" title="Opens original UNNI website. Any identity or data exposure check occurs only on the official site." target="_blank" rel="noopener noreferrer">Check on official site</a>
    <button className="source-breach-close" type="button" onClick={()=>setDismissed(true)} aria-label="Dismiss notice"><X size={15}/></button>
   </div>
   {expanded&&<div className="source-breach-detail">
      <p>Healingpaper reported unauthorized access to certain Gangnam Unni web APIs on September 4, 2026, potentially exposing some customers' personal information. The operator stated that it had blocked the access route, strengthened its security, and contacted the authorities.</p>
      <p>This independent preview does not verify identities or personal-data exposure. Please use the original UNNI website for official information or verification.</p>
      <a href="https://unni.app/us" target="_blank" rel="noopener noreferrer">Open original UNNI notice</a>
    </div>}
 </section>;
}
const SERVICE_GROUPS=["의료·건강","헤어·뷰티","음식·맛집","동네매장","교육·과외","운세·사주","전문상담","아이돌봄","요양·간병","청소·가사","생활수리","이사·운송","부동산","자동차","반려동물","운동·레저","여행·숙박","행사·촬영","디지털","제조·농어촌","동네생활","공공·지역","창업·사업","일자리"];
export function HomeScreen({data,go,medicalOnly=false,children}){
 const [group,setGroup]=useState("의료·건강");
 const sections=data?.homeSections||[];
 const events=data?.events||[];
 const body=sections.length?sections:[{title:data?.homePromo?.title||"Treatment deals",subtitle:data?.homePromo?.subtitle||"",events}];
 return <>
  <div className="hero-search source-search"><button onClick={()=>go("/search")}><Search size={20}/>Search by procedure, clinic, or concern</button></div>
  {!medicalOnly&&<div className="category-scroll" aria-label="서비스 분야">
    {SERVICE_GROUPS.map(name=><button key={name} className={group===name?"active":""} aria-pressed={group===name} onClick={()=>setGroup(name)}>{name}</button>)}
  </div>}
  {group!=="의료·건강"&&<div className="listing-heading"><small>{group} · 등록된 자료가 없습니다.</small><button onClick={()=>setGroup("의료·건강")}>의료·건강 보기</button></div>}
  {group==="의료·건강"&&<>
  {!medicalOnly&&<PublicBreachNotice/>}
  <div className="source-category-strip" aria-label="Browse source categories">{CATEGORIES.map((name,i)=><button key={name} onClick={()=>go("/search?category="+encodeURIComponent(name))}><span className="source-category-icon">{data?.homeCategoryIcons?.[name]?<img src={data.homeCategoryIcons[name]} alt="" loading="lazy"/>:GLYPHS[i]}</span>{name}</button>)}</div>
  {children}
  {!medicalOnly&&<div className="category-scroll" aria-label="의료 서비스">
    <button onClick={()=>go("/hospitals")}>병원·의료진·약국 {data.clinicCount}</button>
    <button onClick={()=>go("/events")}>시술·가격 {data.eventCount}</button>
    <button onClick={()=>go("/hospitals?kind=mdt")}>비대면진료</button>
    <button onClick={()=>go("/hospitals?kind=mdp")}>약국</button>
    {(data.departments||[]).map(dept=><button key={dept} onClick={()=>go("/hospitals?q="+encodeURIComponent(dept))}>{dept}</button>)}
  </div>}
  <HomePromoCarousel slides={data?.homeBanners||[]} go={go}/>
  {body.map((section,i)=>/Unni.s Column/i.test(section.title)?
    <section className="home-section source-column-section" key={i}>
      <SectionHeading title={section.title} more="View more" onMore={()=>go("/contents")}/>
      <div className="source-column-grid">{(data?.articles||[]).slice(0,4).map(a=><ArticleCard key={a.path} item={a} go={go}/>)}</div>
    </section>:
    /Popular Procedures/i.test(section.title)?
    <section className="home-categories" key={i}><SectionHeading title={section.title} more="All" onMore={()=>go("/events")}/>
      <div className="categories-grid">{CATEGORIES.map((name,k)=><button key={name} onClick={()=>go("/search?category="+encodeURIComponent(name))}><span className="category-symbol">{GLYPHS[k]}</span><span>{name}</span></button>)}</div>
    </section>:
    <section className="home-section original-home-deals" key={i}>
      <SectionHeading title={section.title} more={section.events.length?"View all":null} onMore={()=>go("/events")}/>
      {section.subtitle&&<p className="d2-medical-disclaimer">{section.subtitle}</p>}
      {section.banner&&<img className="home-editorial-banner" src={section.banner} alt="" loading="lazy"/>}
      {section.events.length>0&&<div className="offer-grid">{section.events.map(e=><OfferCard key={e.sourceHref} item={e} go={go}/>)}</div>}
    </section>)}
  {!sections.some(section=>/Unni.s Column/i.test(section.title))&&(data?.articles||[]).length>0&&<section className="home-section">
    <SectionHeading title="Unni’s Column" more="View all" onMore={()=>go("/contents")}/>
    <div className="article-list">{data.articles.map(a=><ArticleCard key={a.sourceHref} item={a} go={go}/>)}</div>
  </section>}
  {sections.length===0&&!events.length&&<EmptyState title="Original homepage offers unavailable" route="/events"/>}
  </>}
 </>;
}
export function SearchScreen({go,query,setQuery}){
 function submit(e){e.preventDefault();if(query.trim())go("/search?q="+encodeURIComponent(query.trim()))}
 return <section className="search-screen">
   <form className="search-box" onSubmit={submit}><Search size={20}/><input aria-label="Search" autoFocus placeholder="Search treatments or clinics" value={query} onChange={e=>setQuery(e.target.value)}/>{query&&<button type="button" onClick={()=>setQuery("")}><X size={18}/></button>}<button className="search-submit">Search</button></form>
   <SectionHeading title="Browse treatments"/><div className="search-category-grid">{CATEGORIES.map(c=><button key={c} onClick={()=>go("/search?category="+encodeURIComponent(c))}>{c}<ChevronRight size={17}/></button>)}</div>
   <div className="text-note">Searches the locally saved public catalog. Results and prices are dated observations, not live availability.</div>
 </section>;
}
export function SearchResultsScreen({route,data,go}){
 const params=new URLSearchParams(route.split("?")[1]||"");
 const phrase=params.get("q")||params.get("category")||"";
 const district=params.get("districtName")||"";
 // The gateway already applies verified district IDs to its source request.
 // A second free-text match against card summaries incorrectly discards valid district results.
 const procedures=data.events||[],clinics=data.hospitals||[];
 const viewAll="/events?q="+encodeURIComponent(phrase);
 return <div className="search-results">
  <div className="search-results-top">
   <button className="source-search-again" onClick={()=>go("/search")}><Search size={20}/>{phrase||"Search procedures or clinics"}</button>
   <button className="search-results-location" onClick={()=>go("/district-filter?target=search&q="+encodeURIComponent(phrase))}><MapPin size={18}/>Location</button>
  </div>
  <h1>Results for '{phrase}'{district&&<small className="source-search-selected-location"> · {district} (loaded results)</small>}</h1>
  <section className="search-result-group">
   <SectionHeading title="Procedures" more="View all" onMore={()=>go(viewAll)}/>
   {procedures.length?<div className="offer-grid">{procedures.slice(0,8).map(o=><OfferCard key={o.sourceHref} item={o} go={go}/>)}</div>:
    <EmptyState title="No public treatments on this result page" route={route}/>}
  </section>
  <section className="search-result-group">
   <SectionHeading title="Clinics" more="View all" onMore={()=>go("/hospitals?q="+encodeURIComponent(phrase))}/>
   {clinics.length?<div className="clinic-list">{clinics.slice(0,8).map(c=><ClinicCard key={c.sourceHref} item={c} go={go}/>)}</div>:
    <p className="small-muted">No clinic preview was returned by this public search.</p>}
  </section>
  <section className="search-result-group">
   <SectionHeading title="Reviews"/>
   <p className="small-muted">Individual visitor reviews require an original UNNI account.</p>
   <SourceLink route={route}>Reviews on original search</SourceLink>
  </section>
  <section className="search-result-group"><SectionHeading title="Community"/>
   <p className="small-muted">Public community results are shown on the original source page. Login or private messages are not copied.</p>
   <SourceLink route={route}>Community on original search</SourceLink>
  </section>
 </div>;
}
function Tabs({active,go}){return <div className="listing-tabs"><button className={active==="procedures"?"active":""} onClick={()=>go("/events")}>Procedures</button><button className={active==="clinics"?"active":""} onClick={()=>go("/hospitals")}>Clinics</button><button className={active==="articles"?"active":""} onClick={()=>go("/contents")}>Columns</button></div>;}
export function ListingScreen({route,data,go,query,setQuery}){
 const isClinic=route.startsWith("/hospitals"),isArticles=route.startsWith("/contents");
 const params=new URLSearchParams(route.split("?")[1]||""),originalSort=params.get("viewSort")||params.get("s")||"",originalQuery=params.get("q")||"";
 const [modal,setModal]=useState(false),[sort,setSort]=useState(originalSort),[city,setCity]=useState("All"),[minPrice,setMinPrice]=useState(""),[maxPrice,setMaxPrice]=useState("");
 useEffect(()=>setSort(originalSort),[originalSort]);
 const items=isClinic?data.hospitals:isArticles?data.articles:data.events;
 const numericPrice=item=>Number(String(item.price||"").replace(/[^0-9.]/g,""))||0;
 const numericReviews=item=>Number(String(item.reviewCount||"").replace(/,/g,""))||0;
 const filtered=items.filter(item=>{
   const search=(item.title+" "+item.summary).toLowerCase();
   if(city!=="All"&&!search.includes(city.toLowerCase()))return false;
   const price=numericPrice(item);
   if(minPrice!==""&&(!price||price<Number(minPrice)))return false;
   if(maxPrice!==""&&(!price||price>Number(maxPrice)))return false;
   return true;
 }).sort((a,b)=>{
   switch(sort){
     case "LOWEST_DISCOUNTED_COST":return (numericPrice(a)||Infinity)-(numericPrice(b)||Infinity);
     case "HIGHEST_DISCOUNTED_COST":return numericPrice(b)-numericPrice(a);
     case "HIGHEST_DISCOUNT_RATE":return (b.discountPercent||0)-(a.discountPercent||0);
     case "HIGHEST_RATING_COUNT":return numericReviews(b)-numericReviews(a);
     case "HIGHEST_RATING_AMOUNT":return (Number(b.rating)||0)-(Number(a.rating)||0);
     default:return 0;
   }
 });
 function apply(){
   setModal(false);
   if(sort!==originalSort){
     const next=new URLSearchParams(params);
     next.delete("s");
     if(sort)next.set("viewSort",sort);else next.delete("viewSort");
     const path=route.split("?")[0];
     go(path+(next.toString()?"?"+next.toString():""));
   }
 }
 function submit(e){e.preventDefault();go(isClinic?"/hospitals?q="+encodeURIComponent(query):buildEventRoute({query:query}));}
 const heading=params.get("kind")==="mdt"?"비대면진료 의료진":params.get("kind")==="mdp"?"약국":isArticles?"Beauty columns":isClinic?"Find clinics":params.has("district")?(data.pageTitle||"Area procedures"):originalQuery?"'"+originalQuery+"' Procedures":"All procedures";
 return <div className="listing-page">
  <Tabs active={isArticles?"articles":isClinic?"clinics":"procedures"} go={go}/>
  {!isArticles&&<form className="listing-search" onSubmit={submit}><Search size={20}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search procedures or clinics"/><button>Search</button></form>}
  {!isClinic&&!isArticles&&<div className="category-scroll">{CATEGORIES.map(c=><button key={c} className={originalQuery===c?"active":""} onClick={()=>go(buildEventRoute({query:c,category:c}))}>{c}</button>)}</div>}
  {!isClinic&&!isArticles&&taxonomy.subcategories[originalQuery]?.length>0&&<div className="subcategory-strip"><span>Categories</span><div>{taxonomy.subcategories[originalQuery].map(s=><button key={s.id} onClick={()=>go("/events?q="+encodeURIComponent(s.name)+"&categoryId="+s.id)}>{s.name}</button>)}</div></div>}
  <div className="listing-heading"><div><span>{isArticles?"COLUMNS":isClinic?"CLINICS":"PROCEDURES"}</span><h1>{heading}</h1><small>{items.length.toLocaleString()+" saved records"}</small></div>{!isArticles&&<button onClick={()=>setModal(true)}><SlidersHorizontal size={17}/>Sort / Filter</button>}</div>
  {filtered.length?(isArticles?<div className="article-list">{filtered.map(x=><ArticleCard key={x.sourceHref} item={x} go={go}/>)}</div>:isClinic?<div className="clinic-list">{filtered.map(x=><ClinicCard key={x.sourceHref} item={x} go={go}/>)}</div>:<div className="offer-grid listing-grid">{filtered.map(x=><OfferCard key={x.sourceHref} item={x} go={go}/>)}</div>):<EmptyState title="No matching public records" route={route} detail="No saved records match this query and filter combination."/>}
  {filtered.length>0&&<div className="listing-more"><SourceLink route={route}>Continue on original listing</SourceLink></div>}
  <FilterSheet open={modal} onClose={()=>setModal(false)} sort={sort} setSort={setSort} city={city} setCity={setCity} minPrice={minPrice} setMinPrice={setMinPrice} maxPrice={maxPrice} setMaxPrice={setMaxPrice} onApply={apply}/>
 </div>;
}
export function EventScreen(props){return <EventDetailV2 {...props}/>;}
export function HospitalScreen(props){return <HospitalDetailV2 {...props}/>;}
export function DoctorScreen(props){return <DoctorDetailV2 {...props}/>;}
export function ArticleScreen(props){return <ArticleDetailV2 {...props}/>;}
export function SavedScreen({saved,go}){
 return <section className="listing-page saved-page"><div className="listing-heading"><div><span>YOUR FAVORITES</span><h1>Saved items</h1><small>Saved on this device, without a user account</small></div></div>
  {saved.length?<div className="saved-list">{saved.map(route=><button key={route} onClick={()=>go(route)}><Heart size={18} fill="#fb4773"/>{route}<ChevronRight size={17}/></button>)}</div>:<EmptyState route="/events" title="No saved pages" detail="Save a treatment or clinic using the heart icon."/>}
 </section>;
}
export function AccessLimitedScreen({route,data}){
 const community=route.startsWith("/community"),reviews=route.startsWith("/reviews");
 return <section className="listing-page"><div className="listing-heading"><div><span>{reviews?"REVIEWS":community?"COMMUNITY":"MORE"}</span><h1>{community?"Community":reviews?"Visitor reviews":data?.pageTitle||"More"}</h1></div></div>
  <div className="review-locked"><UsersRound size={30}/><strong>{reviews?"Access to individual reviews is restricted":"Original community and user features"}</strong><p>Personal accounts, private reviews and member posts are not copied or generated by this independent preview. Public pages remain accessible on the original service.</p><SourceLink route={route}>Continue at source</SourceLink></div>
 </section>;
}


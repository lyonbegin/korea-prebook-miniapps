import React from "react";
import {HomeScreen} from "./Screens";
import {getCategory} from "../lib/categoryConfig";
import {aiRoute} from "../lib/platformContext";
import RiverConcierge from "./RiverConcierge";
import {Stethoscope,Hospital,Tags,Pill,BookOpen,LayoutGrid} from "lucide-react";

const categories=getCategory("medical").subcategories;
const sections=[
 ["비대면진료","telemedicine",Stethoscope],["병원 찾기","hospital-list",Hospital],
 ["가격 비교","medical-cost",Tags],["약국 찾기","pharmacy",Pill],
 ["건강 정보","health-landing",BookOpen],["진료 전체","native-home",LayoutGrid]
];
export function medicalRoute(route){
 const [path,query]=route.split("?"),p=new URLSearchParams(query);
 if(!path.startsWith("/category/medical/"))return route;
 const [view,id]=path.slice("/category/medical/".length).split("/");
 if(view==="action")return route;
 if(view==="list"&&p.has("public"))return p.get("tab")==="providers"?"/hospitals":"/events";
 if(view==="compare")return "/medical?cost=시술비";
 if(view==="reviews")return "/medical?tab=치료 후기";
 if(id&&/^\d+$/.test(id)&&Number(id)>=categories.length)return "/"+({provider:"hospitals",expert:"doctors",service:"events"}[view]||"events")+"/"+id;
 const idx=p.get("sub")??(id?.startsWith("demo-medical-")?id.split("-")[2]:id);
 const group=categories[idx]||"";
 const tab=({providers:"병원",experts:"의료진",reviews:"치료 후기"})[p.get("tab")]||"시술 및 진료";
 const params=new URLSearchParams({group,tab:group==="약국"?"병원":tab});
 if(group==="검진"&&tab==="시술 및 진료")params.set("cost","검사비");
 if(view==="service")params.set("focus","1");
 return "/medical?"+params;
}
export function MedicalHub({data,go}){
 return <HomeScreen data={data} go={go} medicalOnly>
  <section className="home-section care-hub">
   <div className="section-heading"><h2>진료와 건강 관리</h2><button onClick={()=>go("/medical")}>통합 목록 ›</button></div>
   <div className="care-grid">{sections.map(([name,path,Icon])=><button key={path} onClick={()=>go("/care/"+path)}><Icon size={21}/>{name}</button>)}</div>
   <div className="category-scroll care-topics">{categories.map((name,i)=><button key={name} onClick={()=>go(medicalRoute("/category/medical/list?sub="+i))}>{name}</button>)}</div>
   <div className="care-links">{[["시술·진료","/events"],["병원","/hospitals"],["의료진","/medical?tab=의료진"],["치료 후기","/medical?tab=치료 후기"],["약값·진료비","/medical?cost=약 가격"]].map(([label,path])=><button key={path} onClick={()=>go(path)}>{label}</button>)}</div>
   <details><summary>의약품·건강 정보</summary><div className="care-links"><button onClick={()=>go("/care/health")}>의약품 정보</button><button onClick={()=>go("/care/health-landing")}>건강연구소</button><button onClick={()=>go("/care/home")}>진료 서비스 안내</button></div></details>
   <details><summary>진료과별 병원 찾기</summary><div className="category-scroll care-topics">{data.departments.map(dept=><button key={dept} onClick={()=>go("/hospitals?q="+encodeURIComponent(dept))}>{dept}</button>)}</div></details>
   <details><summary>전체 시술 분류 {data.taxonomy.length}개</summary>
    {data.taxonomy.filter(x=>!x.parent_category_id).map(parent=><div key={parent.category_id}>
      <div className="category-scroll care-topics">{[parent,...data.taxonomy.filter(x=>x.parent_category_id===parent.category_id)].map(x=><button key={x.category_id} onClick={()=>go("/events?categoryId="+x.category_id+"&q="+encodeURIComponent(x.name_en))}>{x.name_en}</button>)}</div>
    </div>)}
   </details>
  </section>
 </HomeScreen>;
}

// The existing MyDoctor Pages app owns its routing, CSS, menu assets and detail renderer.
export function OriginalCare({route,go}){
 const page=route.split("?")[0].split("/").pop();
 const target=new URLSearchParams(route.split("?")[1]).get("target");
 const name=sections.find(x=>x[1]===page)?.[0]||"진료 상세";
 const params=new URLSearchParams({screen:page});
 if(target?.startsWith("/"))params.set("target",target);
 const src="/korea-prebook-miniapps/?"+params;
 return <div className="care-frame">
   <div className="care-links"><button onClick={()=>go("/category/medical")}>‹ 의료·건강</button><strong>{name}</strong><a href={src} target="_blank" rel="noreferrer">전체 화면 ↗</a></div>
   <iframe title={name} src={src}/>
   <RiverConcierge className="hp-river-inline" onClick={()=>go(aiRoute({category:"medical",service:name,source:route}))}/>
 </div>;
}

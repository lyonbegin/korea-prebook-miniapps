export const categoryImage=id=>import.meta.env.BASE_URL+"category/"+id+".webp";
const keys=["category","service","serviceId","provider","providerId","expert","expertId","option","optionId","price","address","source","record","intent","fresh"];
export function aiRoute(context={}){const params=new URLSearchParams();for(const key of keys){const value=context[key];if(value!==undefined&&value!==null&&String(value)!=="")params.set(key,String(value));}const query=params.toString();return "/ai"+(query?"?"+query:"");}
export function contextFrom(config,item={},extra={}){return {
  category:config?.id||item.categoryId||"",service:item.demo?"[가상 예시] "+(item.serviceTitle||item.title):item.title||extra.service||"",serviceId:item.id||extra.serviceId||"",
  provider:item.providerName||extra.provider||"",providerId:item.providerId||extra.providerId||"",
  expert:item.expertName||extra.expert||"",expertId:item.expertId||extra.expertId||"",
  option:item.demo?[item.unit,item.when].join(" · "):extra.option||item.option||"",optionId:extra.optionId||item.optionId||"",price:extra.price||item.price||"",
  address:extra.address||item.address||"",source:extra.source||item.path||""
};}
export const readAiContext=route=>{const params=new URLSearchParams(route.split("?")[1]||"");return {...Object.fromEntries(keys.map(key=>[key,params.get(key)||""])),recordId:params.get("record")||""};};


export const categoryImage=id=>import.meta.env.BASE_URL+"category/"+id+".webp";
const keys=["category","service","serviceId","provider","providerId","expert","expertId","option","optionId","price","source"];
export function aiRoute(context={}){const params=new URLSearchParams();for(const key of keys){const value=context[key];if(value!==undefined&&value!==null&&String(value)!=="")params.set(key,String(value));}const query=params.toString();return "/ai"+(query?"?"+query:"");}
export function contextFrom(config,item={},extra={}){return {
  category:config?.id||item.categoryId||"",service:item.title||extra.service||"",serviceId:item.id||extra.serviceId||"",
  provider:item.providerName||extra.provider||"",providerId:item.providerId||extra.providerId||"",
  expert:item.expertName||extra.expert||"",expertId:item.expertId||extra.expertId||"",
  option:extra.option||item.option||"",optionId:extra.optionId||item.optionId||"",price:extra.price||item.price||"",
  source:extra.source||item.path||""
};}
export const readAiContext=route=>{const params=new URLSearchParams(route.split("?")[1]||"");return Object.fromEntries(keys.map(key=>[key,params.get(key)||""]));};
export function bookingRoute(context){if(!context.category)return "/";const id=context.serviceId||"0",params=new URLSearchParams();params.set("item",id);if(context.source)params.set("source",context.source);for(const key of ["provider","providerId","expert","expertId","option","optionId","price","service"])if(context[key])params.set(key,context[key]);return `/category/${context.category}/action?${params}`;}

// Build the independent UI registry from actual observed public screen metadata.
import {readFile,writeFile,mkdir} from "node:fs/promises";
import {bookingRoutes,resourceCategories,bookingFilters,reservationLabels} from "./apk-registry.mjs";
const root=process.argv[2]||"output";
const read=async n=>JSON.parse(await readFile(root+"/"+n+".json","utf8"));
const observations=await read("booking_ui_observations"),edges=await read("booking_route_edges"),summary=await read("booking_observation_summary");
if(!Array.isArray(observations)||!Array.isArray(edges))throw Error("invalid observation artifacts");
const allowed=new Set(bookingRoutes.map(r=>r.url));
const rows=observations.filter(o=>o.state==="observed"&&allowed.has(o.category_route));
const templates=bookingRoutes.map(route=>{
 const pages=rows.filter(o=>o.category_route===route.url);
 const fields=pages.flatMap(p=>(p.controls||[]).map(c=>({sourceUrl:p.url,...c,evidence:"visible_dom_control",semanticVerified:false})));
 return {routeKey:route.key,sourceUrl:route.url,sourceKind:"APK_configured_route",pages:pages.map(p=>({url:p.url,depth:p.depth,headings:p.headings,structure:p.structure,buttons:p.buttons})),fields,bookingFormVerified:false,stage:fields.length?"observed_input_candidates":"no_visible_input_candidates"};
});
const registry={schemaVersion:"0.5",runtimeSource:"public_ui_observation",industryResourceLabels:resourceCategories,searchFilterResourceLabels:bookingFilters,reservationResourceLabels:reservationLabels,templates,routeEdges:edges.filter(e=>allowed.has(e.category_route)),actualObservedPages:rows.length,actualObservedDetailPages:rows.filter(p=>p.depth>0).length,actualVisibleControls:templates.reduce((n,t)=>n+t.fields.length,0),completeFormsVerified:0,fullIndustryCoverage:false,bookingSubmissionEnabled:false};
await mkdir("output",{recursive:true});
await writeFile("output/booking-ui-registry.json",JSON.stringify(registry,null,2));
const report={state:registry.actualVisibleControls?"OBSERVED_CONTROL_CANDIDATES":"BLOCKED_NO_VISIBLE_CONTROLS",sourcePages:summary.pages_observed,detailPages:registry.actualObservedDetailPages,routeEdges:registry.routeEdges.length,visibleControls:registry.actualVisibleControls,completeFormsVerified:0,missing:["complete form flow validation","authorized data payloads","all industry hierarchy"],nextStage:registry.actualVisibleControls?"manual_semantic_validation_then_adapter":"authorized Android runtime or approved provider export required"};
await writeFile("output/booking-ui-gate.json",JSON.stringify(report,null,2));
console.log(JSON.stringify(report));

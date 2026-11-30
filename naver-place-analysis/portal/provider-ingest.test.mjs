import assert from "node:assert/strict";
import {ingest,readiness,roots,bookingPaths,SOURCE} from "./provider-ingest.mjs";
import {normalize,validateReservation} from "./engine.mjs";
import {mkdir,writeFile} from "node:fs/promises";
const entries=[
 ["BookingTabShortCutLayout",{rows:[{items:[{key:"food",label:"음식점"}]}]}],
 ["BookingTabShortCutGroup",{groups:[{label:"예시 그룹",items:[{key:"food",label:"음식점"}]}]}],
 ["BookingTabComponentLayout",{components:[{key:"section",template:"SAMPLE",label:"예시 섹션"}]}],
 ["BookingTabComponent",{metadata:{key:"section"},items:[{__typename:"BookingTabPoiCard",placeInfo:{placeId:"fixture1",name:"예시 업체"}}]}],
 ["BookingTabHomeBanner",{items:[]}],
 ["BookingTabSearchPageShortCut",{items:[]}],
 ["BookingTabSearchFilterShortCut",{items:[]}],
 ["searchPlace",{businesses:{items:[{id:"fixture1",name:"예시 업체",address:{fullRoadAddress:"예시 도로명"},category:{category:"음식점"}}]}}],
 ["searchNearByPlace",{businesses:{items:[]}}],
 ["placeList",{filtersInfo:{filters:[{key:"sample",items:[{id:"sample",name:"예시 필터",value:"sample"}]}]},businesses:{items:[{id:"fixture1",name:"예시 업체",realTimeBookingInfo:{itemId:"fixture_item",itemName:"예시 상품",timeSlots:[{date:"2026-12-01",time:"12:00",available:true}],reservationPeopleNumber:{min:1,max:4}}}]}}],
 ["GetPlace",{name:"예시 업체"}],
 ["PlaceDetail",{id:"fixture1",name:"예시 업체",category:{category:"음식점",categoryCode:"fixture",categoryPath:["예시"]},fineDining:{},naverBooking:{promotionTitle:"예시"}}],
 ["MenuSheetPlaceDetail",{address:{formattedAddress:"예시"}}]
];
const responses=entries.map(([operation,root])=>({operation,response:{data:{[roots[operation]]:root}}}));
const r=ingest({mode:"fixture",responses}),ui=normalize(r);let n=0;
function test(name,fn){fn();n++;console.log("PASS",name)}
test("static source inventory",()=>assert.deepEqual([Object.keys(roots).length,bookingPaths.length,SOURCE.fieldPaths],[13,17,892]));
test("all fixture operations accepted",()=>assert.equal(r.coverage.operationsAccepted,13));
test("nested address survives merge",()=>assert.equal(ui.places[0].address,"예시 도로명"));
test("nested category survives merge",()=>assert.equal(ui.places[0].category,"음식점"));
test("layout/card assembly",()=>assert.equal(ui.sections[0].cards[0].title,"예시 업체"));
test("detail category path",()=>assert.deepEqual(r.details.fixture1.categoryInfo.categoryPath,["예시"]));
test("filter options",()=>assert.equal(r.filters[0].items[0].value,"sample"));
test("time and people fields",()=>assert.deepEqual(ui.places[0].booking.people,{min:1,max:4}));
test("no booking confirmation",()=>assert.equal(validateReservation(ui.places[0].booking,{date:"2026-12-01",time:"12:00",people:2}).canSubmit,false));
test("authorized mode requires evidence",()=>assert.throws(()=>ingest({mode:"authorized_input",responses})));
test("empty ingestion stays incomplete",()=>assert.equal(readiness(ingest({mode:"authorized_input",responses:[]})).missing.length,13));
test("GraphQL errors not accepted",()=>assert.equal(ingest({mode:"fixture",responses:[{operation:"GetPlace",response:{errors:[{}],data:{nmapSummaryBusiness:{}}}}]}).coverage.operationsAccepted,0));
test("fixture never counted as verified",()=>assert.equal(readiness(r).complete,false));
await mkdir("output",{recursive:true});
const summary={tests:n,passed:n,static:SOURCE,fixtureCoverage:r.coverage,actualProviderRecords:0,actualFormsVerified:0,state:"OFFLINE_ADAPTER_TESTED"};
await writeFile("output/provider-ingest-summary.json",JSON.stringify(summary,null,2));await writeFile("output/provider-ingest-fixture.json",JSON.stringify(r,null,2));console.log(JSON.stringify(summary));

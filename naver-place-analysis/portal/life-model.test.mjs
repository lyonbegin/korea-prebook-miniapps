import assert from "node:assert/strict";
import {categories,normalizeRecord,importData,mergeRecords,filterRecords,layoutFor,formFor,validateDraft} from "./life-model.mjs";
assert.equal(categories.length,15);
for(const c of categories){assert.ok(layoutFor(c.key));assert.equal(formFor({industry:c.key}).providerFormVerified,false)}
const list={event:"AJAX_BODY",status:200,body:[{data:{placeList:{businesses:{items:[{id:"test1",name:"예시 미용실",address:"서울 강서구",category:"미용",hasBooking:true,representativePrice:{price:12000}},{id:"test2",name:"예시 카페",category:"카페",address:"서울 강서구"}]}}}}]};
const detail={event:"AJAX_BODY",status:200,body:{data:{placeDetail:{id:"test1",name:"예시 미용실",address:{roadAddress:"서울 강서구 예시로"},businessHours:"10:00~20:00"}}}};
const extra={event:"AJAX_BODY",status:200,body:{data:{placeDetail:{id:"test3",name:"별도 상세",address:"다른 지역"}}}};
const rows=importData([list,detail,extra].map(JSON.stringify).join("\n"));
assert.equal(rows.length,3);const p=rows.find(x=>x.id==="test1");assert.equal(p.source,"matched");assert.equal(p.detail,true);assert.equal(p.booking,true);assert.equal(p.price.price,12000);assert.equal(p.address,"서울 강서구 예시로");assert.equal(p.industry,"beauty");
assert.equal(rows.find(x=>x.id==="test3").source,"detail");
assert.equal(filterRecords(rows,"서울 강서구","beauty",{booking:true}).length,1);
assert.equal(filterRecords(rows,"카페","cafe").length,1);
assert.equal(filterRecords(rows,"없는 지역").length,0);
assert.throws(()=>importData('{"mode":"fixture","places":[]}'));
assert.equal(importData(JSON.stringify({event:"AJAX_BODY",status:400,body:detail.body})).length,0);
const contract={schemaVersion:"0.1",mode:"authorized_input",source:"test-contract",exportedAt:"2026-12-04T00:00:00+09:00",records:{
 categories:[{id:"cat-beauty",label:"뷰티",industryKey:"beauty"}],
 places:[{id:"contract-place-1",name:"테스트 미용실",categoryId:"cat-beauty",industryKey:"beauty",address:"서울 강서구",hasBooking:true,bookingBusinessId:"booking-1"}],
 details:[{placeId:"contract-place-1",name:"테스트 미용실",publicPhone:"02-000-0000",businessHours:"10:00~20:00"}],
 products:[{id:"product-1",placeId:"contract-place-1",bookingBusinessId:"booking-1",kind:"SERVICE",name:"커트",price:{amount:15000,currency:"KRW"}}],
 schedules:[{bookingBusinessId:"booking-1",productId:"product-1",date:"2026-12-10",startAt:"2026-12-10T10:00:00+09:00",available:false}],
 media:[{placeId:"contract-place-1",kind:"image",permittedUrl:"https://example.com/place.jpg"}],
 reviewStats:[{placeId:"contract-place-1",count:8,rating:4.7}],
 links:[{placeId:"contract-place-1",kind:"booking",verifiedPublicUrl:"https://example.com/booking"}],
 filters:[{scope:"beauty",key:"style",label:"스타일",options:[]}]
},coverage:{details:"observed",schedules:"not_observed"}};
const contractRows=importData(JSON.stringify(contract));
assert.equal(contractRows.length,1);
const cp=contractRows[0];
assert.equal(cp.id,"contract-place-1");
assert.equal(cp.detail,true);
assert.equal(cp.industry,"beauty");
assert.equal(cp.reviewCount,8);
assert.equal(cp.rating,4.7);
assert.equal(cp.phone,"02-000-0000");
assert.equal(cp.products.length,1);
assert.equal(cp.schedules.length,1);
assert.equal(cp.media.length,1);
assert.equal(cp.links.length,1);
assert.equal(cp.filters.length,1);
assert.equal(cp.price.price,15000);
assert.throws(()=>importData(JSON.stringify({...contract,schemaVersion:"9.9"})),/지원하지 않는 HITEL 데이터 버전/);
assert.throws(()=>importData(JSON.stringify({...contract,mode:"fixture"})),/테스트 데이터/);
assert.throws(()=>importData(JSON.stringify({...contract,source:"",mode:"authorized_input"})),/source, exportedAt, records/);
assert.equal(normalizeRecord({name:"ID 없음"}),null);
assert.equal(mergeRecords([p,p]).length,1);
assert.equal(validateDraft(formFor(p),{}).valid,false);
assert.equal(validateDraft(formFor(p),{service:"커트",date:"2026-12-04",time:"10:00"}).valid,true);
console.log("PASS 15 industries, same-ID merge, unmatched detail, local search, booking filter, fixture refusal, draft validation");

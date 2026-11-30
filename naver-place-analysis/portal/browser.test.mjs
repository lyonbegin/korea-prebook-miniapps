import {chromium} from "playwright";
import assert from "node:assert/strict";
import {mkdir} from "node:fs/promises";
import {nativeTemplates,resolveTemplate,bizItemTypes,layoutKinds} from "./native-schema.mjs";
const b=await chromium.launch({headless:true});
try{
 const p=await b.newPage({viewport:{width:390,height:844}});
 const errors=[];p.on("pageerror",e=>errors.push(e.message));
 await p.goto("http://127.0.0.1:8765/naver-place-analysis/portal/");
 await p.locator("#categories button").first().waitFor();
 assert.equal(await p.locator("#categories button").count(),5);
 assert.equal(await p.locator("#apk-categories .card").count(),15);
 assert.equal(await p.locator("#apk-filters span").count(),9);
 assert.equal(await p.locator("#apk-routes a").count(),6);
 assert.equal(await p.locator("#apk-routes a").first().getAttribute("href"),"https://booking.map.naver.com/products/program");
 await p.getByRole("button",{name:"음식점",exact:true}).last().click();
 assert.equal(await p.locator("#places article").count(),1);
 await p.getByRole("button",{name:"상세 · 예약"}).click();
 assert.equal(await p.locator("dialog").isVisible(),true);
 assert.equal(await p.getByRole("button",{name:"예약 확정 (미연결)"}).isDisabled(),true);
 await p.getByLabel("예약 인원").fill("9");
 assert.match(await p.locator("#form-status").innerText(),/범위 오류/);
 await mkdir("output",{recursive:true});await p.screenshot({path:"output/reservation.png"});
 await p.getByRole("button",{name:"닫기"}).click();
 await p.getByRole("button",{name:"초기화"}).click();
 await p.getByRole("textbox",{name:"장소 검색"}).fill("예시 숙소");
 assert.equal(await p.locator("#places article").count(),1);
 await p.getByRole("button",{name:"초기화"}).click();
 const kinds=new Set();
 assert.equal(await p.locator("#template-picker option").count(),25);
 assert.equal(await p.locator("#product-types span").count(),bizItemTypes.length);
 for(const t of nativeTemplates){
  await p.getByLabel("UI 템플릿").selectOption(t);
  const spec=resolveTemplate(t);
  assert.equal(spec.verifiedStatic,true);
  assert.equal(await p.locator("#template-preview").getAttribute("data-kind"),spec.kind);
  assert.equal(await p.locator("#template-preview article").count(),4);
  kinds.add(spec.kind);
 }
 assert.equal(kinds.size,layoutKinds.length);
 await p.getByLabel("UI 템플릿").selectOption("GALLERY_POI");
 await p.locator("#template-preview").screenshot({path:"output/template-gallery.png"});
 await p.screenshot({path:"output/portal.png",fullPage:true});
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({browser:"chromium",viewport:"390x844",category:true,nativeTemplatesTested:25,layoutKindsTested:9,apkRegistry:true,search:true,detail:true,formValidation:true,submitDisabled:true,pageErrors:errors.length,providerRuntimeVerified:false}));
}finally{await b.close()}

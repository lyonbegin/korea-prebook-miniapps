import {chromium} from "playwright";
import assert from "node:assert/strict";
import {mkdir} from "node:fs/promises";
const b=await chromium.launch({headless:true});
try{
 const p=await b.newPage({viewport:{width:390,height:844}});
 const errors=[];p.on("pageerror",e=>errors.push(e.message));
 await p.goto("http://127.0.0.1:8765/naver-place-analysis/portal/");
 await p.locator("#categories button").first().waitFor();
 assert.equal(await p.locator("#categories button").count(),5);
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
 await p.screenshot({path:"output/portal.png",fullPage:true});
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({browser:"chromium",viewport:"390x844",category:true,search:true,detail:true,formValidation:true,submitDisabled:true,pageErrors:errors.length,providerRuntimeVerified:false}));
}finally{await b.close()}

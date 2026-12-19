const {chromium}=require("playwright");
const assert=require("node:assert/strict");const fs=require("node:fs");fs.mkdirSync("offline-qa",{recursive:true});
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE_PATH||undefined,args:["--no-sandbox"]});try{
const p=await b.newPage({viewport:{width:390,height:844}});const base="http://127.0.0.1:4173/korea-prebook-miniapps/unni/";
const external=[];await p.route("**/*",r=>{if(!r.request().url().startsWith("http://127.0.0.1:4173/")){external.push(r.request().url());return r.abort()}return r.continue()});
await p.goto(base);await p.locator(".offer-card").first().waitFor();console.log("OFFLINE_HOME",await p.locator(".offer-card").count());await p.screenshot({path:"offline-qa/home.png"});
await p.locator(".offer-card").first().click();await p.locator("h1").first().waitFor();console.log("OFFLINE_EVENT",await p.locator("h1").first().innerText());await p.screenshot({path:"offline-qa/event.png"});await p.reload();await p.locator("h1").first().waitFor();
await p.goto(base+"#/hospitals");await p.locator(".clinic-card").first().waitFor();console.log("OFFLINE_CLINICS",await p.locator(".clinic-card").count());await p.screenshot({path:"offline-qa/clinics.png"});await p.locator(".clinic-card").first().click();await p.locator("h1").first().waitFor();
await p.goto(base+"#/events");await p.locator(".offer-card").first().waitFor();console.log("OFFLINE_EVENTS",await p.locator(".offer-card").count());await p.screenshot({path:"offline-qa/events.png"});
await p.goto(base+"#/search?category=Skin");await p.locator(".offer-card").first().waitFor();console.log("OFFLINE_CATEGORY",await p.locator(".offer-card").count());
await p.goto(base+"#/district-filter?returnToHome=true");await p.locator(".district-region-list button").first().waitFor();console.log("OFFLINE_REGIONS",await p.locator(".district-region-list button").count());
await p.goto(base+"#/inquiries");await p.getByText("My local drafts").waitFor();
assert.equal(external.filter(x=>x.includes("railway.app")).length,0);console.log("OFFLINE_EXTERNAL_REQUESTS",external.length,"RAILWAY_REQUESTS",0,"PASS");
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});

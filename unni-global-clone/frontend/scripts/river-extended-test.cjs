const {chromium}=require('playwright');const assert=require('node:assert/strict');const fs=require('node:fs');const qaDir=process.env.RIVER_QA_DIR||'offline-qa';fs.mkdirSync(qaDir,{recursive:true});
const ids=['medical','beauty','food','shops','education','fortune','professional','childcare','eldercare','cleaning','repair','moving','realestate','auto','pets','fitness','travel','events','digital','manufacturing','community','public','business','jobs'];
(async()=>{const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE_PATH||undefined,args:['--no-sandbox']});const page=await browser.newPage({viewport:{width:390,height:844}});const errors=[];page.on('pageerror',e=>errors.push(String(e)));const base=process.env.RIVER_TEST_BASE||'http://127.0.0.1:4173';
try{
 await page.goto(base+'/');await page.evaluate(()=>localStorage.clear());
 for(const id of ids){await page.goto(base+`/category/${id}/service/0`);await page.locator('.hp-river-sticky').waitFor();assert.equal(await page.getByRole('button',{name:'상담하기',exact:true}).count(),0,id);assert.equal(await page.getByRole('button',{name:'예약하기',exact:true}).count(),0,id);const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth);assert.ok(overflow<=2,id+' overflow '+overflow);}
 console.log('ALL_RIVER_DETAILS',ids.length);
 await page.goto(base+'/category/beauty/service/0');await page.getByRole('button',{name:'커트 관심등록'}).click();await page.goto(base+'/category/beauty/compare?items=type-0,type-1');await page.locator('.hp-compare-table').waitFor();
 await page.goto(base+'/my?tab=saved');await page.getByText('커트',{exact:true}).first().waitFor();assert.equal(await page.getByRole('button',{name:'리버에게 묻기',exact:true}).count(),1);
 await page.getByRole('button',{name:'최근·비교',exact:true}).click();assert.match(await page.locator('.my-library').innerText(),/커트/);assert.match(await page.locator('.my-library').innerText(),/커트 · 펌|커트.*펌/);
 console.log('SAVED_RECENT_COMPARE_PASS');
 await page.getByRole('button',{name:'메뉴 및 설정'}).click();await page.getByRole('button',{name:'AI 연결·음성·추론 설정'}).click();await page.locator('.app-settings-dialog[open]').waitFor();await page.locator('.settings-key-form input').fill('synthetic-test-key');await page.getByRole('button',{name:'이 브라우저에 연결 저장'}).click();assert.equal(await page.evaluate(()=>localStorage.getItem('hitel-photo-dev-api-key-v1')),'synthetic-test-key');
 await page.locator('.settings-toggle input').first().check();assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem('hitel:ai-settings:v1')).autoRead),true);await page.getByRole('button',{name:'설정 닫기'}).click();
 await page.getByRole('button',{name:'메뉴 및 설정'}).click();await page.getByRole('button',{name:'계정·동기화',exact:true}).click();await page.getByText('현재 이 브라우저에서 이용 중').waitFor();await page.getByRole('button',{name:'설정 닫기'}).click();
 console.log('HAMBURGER_SETTINGS_ACCOUNT_PASS');
 let requestBody='';await page.route('https://api.openai.com/v1/chat/completions',async route=>{requestBody=route.request().postData()||'';await route.fulfill({status:200,contentType:'text/event-stream',body:'data: {"choices":[{"delta":{"content":"테스트 리버 답변"}}]}\n\ndata: [DONE]\n\n'});});
 await page.goto(base+'/category/beauty/service/0');await page.getByRole('button',{name:'리버와 상담·예약 진행'}).click();await page.getByLabel('AI 상담 질문').fill('예약 조건을 알려줘');await page.locator('.ai-send').click();await page.getByText('테스트 리버 답변',{exact:true}).waitFor();assert.match(requestBody,/커트/);assert.match(requestBody,/대화에서 진행/);
 console.log('MOCK_AI_CONTEXT_STREAM_PASS');
 await page.goto(base+'/events/163294');await page.locator('.d2-river-sticky').waitFor();assert.equal(await page.getByRole('button',{name:'상담하기',exact:true}).count(),0);assert.equal(await page.getByRole('button',{name:'예약하기',exact:true}).count(),0);await page.screenshot({path:qaDir+'/medical-river.png'});
 await page.getByRole('button',{name:'메뉴 및 설정'}).click();await page.getByRole('button',{name:'계정·동기화',exact:true}).click();await page.getByText('현재 이 브라우저에서 이용 중').waitFor();await page.getByRole('button',{name:'설정 닫기'}).click();
 await page.getByRole('button',{name:'리버와 상담·예약 진행'}).click();await page.locator('.ai-context-card').waitFor();assert.match(await page.locator('.ai-context-card').innerText(),/Potenza Full Face/);
 console.log('MEDICAL_RIVER_SETTINGS_CONTEXT_PASS');
 console.log('ERRORS',JSON.stringify(errors));assert.equal(errors.length,0);
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});

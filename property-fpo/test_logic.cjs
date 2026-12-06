const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
class E {
 constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.value='';this.textContent='';this.className=''}
 append(...xs){this.children.push(...xs)}
 replaceChildren(...xs){this.children=xs}
 setAttribute(k,v){this[k]=v}
 click(){this.onclick()}
}
const ids=['stats','query','group','pages','title','intent','status','phone','links','others','xmlquery','xmls','xmlinfo','related','all'];
const elements=Object.fromEntries(ids.map(i=>[i,new E('div')]));
const code=fs.readFileSync(path.join(__dirname,'atlas.html'),'utf8').split('<script>')[1].split('</script>')[0];
const ctx=vm.createContext({document:{getElementById:id=>elements[id],createElement:t=>new E(t)},history:{replaceState(){}},location:{hash:''}});
vm.runInContext(code,ctx);
const run=s=>vm.runInContext(s,ctx);
assert.equal(elements.pages.children.length,168);
const pids=elements.pages.children.map(x=>x.dataset.page);
let links=0,choices=0;
for(const id of pids){
 elements.pages.children.find(x=>x.dataset.page===id).click();
 assert(elements.title.textContent.startsWith(id+' ·'));
 assert(elements.phone.children.length>=2);
 for(const l of [...elements.links.children].filter(x=>x.tag==='button')){
  const target=l.textContent.split(' ')[0];l.click();assert(elements.title.textContent.startsWith(target+' ·'));
  elements.pages.children.find(x=>x.dataset.page===id).click();links++;
 }
 const btn=elements.phone.children.flatMap(x=>x.children).find(x=>x.tag==='button');
 if(btn){btn.click();assert.equal(btn.textContent,'선택됨 (모의)');btn.click();assert.equal(btn.textContent,'모의 선택');choices++}
}
elements.all.click();assert.equal(elements.xmls.children.length,626);
for(const x of elements.xmls.children){x.click();assert(elements.xmlinfo.children[0].textContent.startsWith(x.dataset.xml+' ·'));assert(elements.xmlinfo.children[3].children.length)}
elements.xmlquery.value='X001';elements.xmlquery.oninput();assert.equal(elements.xmls.children.length,1);
elements.query.value='A01';elements.query.oninput();assert.equal(elements.pages.children.length,1);
elements.query.value='';elements.group.value='N';elements.group.onchange();assert.equal(elements.pages.children.length,22);
const result={harness:'Node VM + minimal DOM test double (not browser/emulator)',pages_passed:pids.length,xml_trees_passed:626,proposed_navigation_passed:links,mock_choice_pages_passed:choices,filter_search_passed:3,real_browser_test:'blocked: installed Chromium launcher references missing executable',native_android_test:'not performed'};
fs.writeFileSync(path.join(__dirname,'logic-results.json'),JSON.stringify(result,null,2));console.log(result);

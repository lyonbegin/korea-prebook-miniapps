import assert from "node:assert/strict";
import {industryRegistry,buildForm,validateDraft,coverage} from "./industry-engine.mjs";
import {bizItemTypes,nativeTemplates} from "./native-schema.mjs";
import {mkdir,writeFile} from "node:fs/promises";
let passed=0;function test(n,fn){fn();passed++;console.log("PASS",n)}
test("15 distinct APK industry labels",()=>assert.equal(new Set(industryRegistry.map(i=>i.key)).size,15));
test("every design uses known template",()=>assert.ok(industryRegistry.every(i=>nativeTemplates.includes(i.template)&&i.mappingOrigin==="hitel_design"&&!i.providerFormVerified)));
let combinations=0;
for(const i of industryRegistry)for(const t of bizItemTypes){const f=buildForm(i.key,t);assert.equal(new Set(f.fields.map(x=>x.key)).size,f.fields.length);assert.equal(f.canSubmit,false);assert.equal(validateDraft(f,{}).canSubmit,false);combinations++}
test("90 industry/product combinations",()=>assert.equal(combinations,90));
test("restaurant valid draft",()=>assert.equal(validateDraft(buildForm("food"),{date:"2026-12-03",time:"12:00",people:2}).valid,true));
test("restaurant invalid date and time",()=>assert.deepEqual(Object.keys(validateDraft(buildForm("food"),{date:"2026-02-30",time:"24:00",people:2}).errors),["date","time"]));
test("hotel checkout ordering",()=>assert.ok(validateDraft(buildForm("lodging"),{checkIn:"2026-12-04",checkOut:"2026-12-03",people:2,room:"예시 객실"}).errors.checkOut));
test("hotel complete draft",()=>assert.equal(validateDraft(buildForm("lodging"),{checkIn:"2026-12-04",checkOut:"2026-12-05",people:2,room:"예시 객실"}).valid,true));
test("delivery no visit slots",()=>assert.deepEqual(buildForm("food","DELIVERY").fields.map(f=>f.key),["product","deliveryAddress","quantity"]));
test("pickup no required people or date",()=>assert.deepEqual(buildForm("cafe","PICKUP").fields.map(f=>f.key),["product","pickupTime"]));
test("invalid integer",()=>assert.ok(validateDraft(buildForm("food","DELIVERY"),{product:"예시",deliveryAddress:"예시",quantity:"1.5"}).errors.quantity));
test("train route validation",()=>assert.ok(validateDraft(buildForm("train_ticket"),{origin:"서울",destination:"서울",date:"2026-12-03",time:"10:00",people:1}).errors.destination));
test("unknown mode rejected",()=>assert.throws(()=>buildForm("food","UNKNOWN")));
test("nature not presumed bookable",()=>assert.equal(buildForm("nature").fields.length,0));
test("no provider forms claimed",()=>assert.equal(coverage.providerFormsVerified,0));
await mkdir("output",{recursive:true});
await writeFile("output/industry-registry.json",JSON.stringify({coverage,industries:industryRegistry,forms:industryRegistry.flatMap(i=>bizItemTypes.map(t=>buildForm(i.key,t)))},null,2));
const summary={tests:passed,passed,combinations,coverage};await writeFile("output/industry-summary.json",JSON.stringify(summary,null,2));console.log(JSON.stringify(summary));

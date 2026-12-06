package kr.property.core;
import android.app.Instrumentation;
import android.os.Bundle;
import android.content.Context;
import android.util.Log;
import java.time.Instant;
import java.util.*;
public final class CoreRunner extends Instrumentation {
 private boolean ui; private int pass=0,fail=0;private Context ctx;private PropertyStore st;private long home,shop;
 interface Check {void run() throws Exception;}
 @Override public void onCreate(Bundle b){super.onCreate(b);ui="ui".equals(b.getString("suite"));start();}
 private static void eq(Object a,Object b){if(!Objects.equals(a,b))throw new AssertionError("expected "+b+" got "+a);}
 private static void yes(boolean a){if(!a)throw new AssertionError("condition false");}
 private static void rejected(Check c)throws Exception{try{c.run();}catch(IllegalArgumentException|android.database.sqlite.SQLiteConstraintException expected){return;}throw new AssertionError("expected rejection");}
 private static Map<String,String> pair(String a,String b,String c,String d){Map<String,String> m=new HashMap<>();m.put(a,b);m.put(c,d);return m;}
 private String time(int days){return Instant.now().plusSeconds(days*86400L).toString();}
 private String id(long n){return Long.toString(n);}
 private void seed(){home=st.createListing("owner","HOME","서울 강서구","마곡 방",1000,65);shop=st.createListing("seller","SHOP","서울 마포구","홍대 상가",3000,180);st.setCondition(home,"owner","LH","YES","fixture","2026-12-06");st.setCondition(home,"owner","pet","ASK","fixture","2026-12-06");st.setCondition(shop,"seller","business","YES","fixture","2026-12-06");st.bindLandlord(home,"owner","landlord");st.bindLandlord(shop,"seller","shoplandlord");st.publish(home,"owner");st.publish(shop,"seller");}
 private void test(String id,String requirements,Check c){long t=System.currentTimeMillis();String result="PASS",detail="ok";try{ctx.deleteDatabase("property-lab.db");st=new PropertyStore(ctx);seed();c.run();pass++;}catch(Throwable e){fail++;result="FAIL";detail=e.toString().replace('|','/').replace('\n',' ');Log.e("PROPERTY_TEST",id,e);}finally{if(st!=null)st.close();}
  String line="PROPERTY_CASE|"+id+"|"+requirements+"|"+result+"|"+(System.currentTimeMillis()-t)+"|"+detail;Log.i("PROPERTY_TEST",line);Bundle b=new Bundle();b.putString("stream",line+"\n");sendStatus(0,b);}
 @Override public void onStart(){ctx=getTargetContext();if(ui){new UiChecks(this).run();return;}try{
 test("T001","A01,A02,A10",()->{eq(st.search("HOME","강서",2000,100,Collections.emptyMap()),Collections.singletonList(home));eq(st.search("SHOP","마포",4000,200,Collections.emptyMap()),Collections.singletonList(shop));});
 test("T002","A03,A08,N01,N02",()->eq(st.search("HOME","서울",2000,100,pair("LH","YES","pet","ASK")),Collections.singletonList(home)));
 test("T003","A08,K02",()->eq(st.search("HOME","서울",2000,100,Collections.singletonMap("pet","YES")),Collections.emptyList()));
 test("T004","A08,N03",()->{st.setCondition(home,"owner","pet","UNKNOWN","unknown","2026-12-06");eq(st.search("HOME","서울",2000,100,Collections.singletonMap("pet","UNKNOWN")),Collections.singletonList(home));eq(st.value("SELECT source FROM condition WHERE id=? AND name='pet'",id(home)),"unknown");});
 test("T005","A09,A10",()->{eq(st.search("HOME","강서",999,100,Collections.emptyMap()),Collections.emptyList());eq(st.search("HOME","강서",1000,65,Collections.emptyMap()),Collections.singletonList(home));eq(st.search("HOME","강서",1000,64,Collections.emptyMap()),Collections.emptyList());});
 test("T006","A04,A05,K02",()->eq(st.search("HOME","부산",10000,500,Collections.emptyMap()),Collections.emptyList()));
 test("T007","G03,G05,G07,G10",()->{long n=st.createListing("new","HOME","부산","새집",0,40);eq(st.value("SELECT status FROM listing WHERE id=?",id(n)),"DRAFT");eq(st.search("HOME","부산",1000,100,Collections.emptyMap()),Collections.emptyList());});
 test("T008","G03,G10",()->{rejected(()->st.createListing("new","SALE","서울","매매",0,0));rejected(()->st.createListing("new","HOME","서울","임대",-1,0));});
 test("T009","G17,G18,G19,G20",()->{st.pause(home,"owner");eq(st.search("HOME","서울",5000,500,Collections.emptyMap()),Collections.emptyList());st.publish(home,"owner");eq(st.search("HOME","서울",5000,500,Collections.emptyMap()),Collections.singletonList(home));st.closeListing(home,"owner");st.publish(home,"owner");eq(st.value("SELECT status FROM listing WHERE id=?",id(home)),"CLOSED");});
 test("T010","G21,G28,N05",()->{rejected(()->st.pause(home,"intruder"));rejected(()->st.setCondition(home,"intruder","LH","NO","x","2026-12-06"));});
 test("T011","G08,G09,N03",()->{st.setCondition(home,"owner","LH","NO","correction","2026-12-07");eq(st.search("HOME","서울",5000,500,Collections.singletonMap("LH","YES")),Collections.emptyList());eq(st.value("SELECT stamp FROM condition WHERE id=? AND name='LH'",id(home)),"2026-12-07");rejected(()->st.setCondition(home,"owner","LH","MAYBE","x","2026-12-06"));});
 test("T012","C01,C02,G11,G12",()->{long a=st.slot(home,"owner",time(2));yes(a>0);rejected(()->st.slot(home,"owner",time(-1)));});
 test("T013","G12,G13",()->{String at=time(2);long a=st.slot(home,"owner",at);rejected(()->st.slot(home,"owner",at));st.blockSlot(a,"owner");rejected(()->st.requestVisit(a,"visitor"));});
 test("T014","C04,C05,G22",()->{long a=st.slot(home,"owner",time(2)),v=st.requestVisit(a,"visitor");eq(st.value("SELECT state FROM visit WHERE id=?",id(v)),"REQUESTED");st.acceptVisit(v,"owner");eq(st.value("SELECT state FROM visit WHERE id=?",id(v)),"CONFIRMED");});
 test("T015","C04,G13,G22",()->{long a=st.slot(home,"owner",time(2));st.requestVisit(a,"visitor");rejected(()->st.requestVisit(a,"second"));rejected(()->st.blockSlot(a,"owner"));});
 test("T016","C05,G22",()->{long v=st.requestVisit(st.slot(home,"owner",time(2)),"visitor");rejected(()->st.acceptVisit(v,"intruder"));});
 test("T017","C08",()->{long a=st.slot(home,"owner",time(2)),b=st.slot(home,"owner",time(3)),v=st.requestVisit(a,"visitor");st.acceptVisit(v,"owner");st.moveVisit(v,"visitor",b);eq(st.number("SELECT slot FROM visit WHERE id=?",id(v)),b);eq(st.value("SELECT state FROM visit WHERE id=?",id(v)),"REQUESTED");});
 test("T018","C08",()->{long a=st.slot(home,"owner",time(2)),b=st.slot(home,"owner",time(3)),v=st.requestVisit(a,"visitor");st.requestVisit(b,"other");rejected(()->st.moveVisit(v,"visitor",b));eq(st.number("SELECT slot FROM visit WHERE id=?",id(v)),a);});
 test("T019","C09,C18",()->{long a=st.slot(home,"owner",time(2)),v=st.requestVisit(a,"visitor");rejected(()->st.cancelVisit(v,"intruder","x"));st.cancelVisit(v,"visitor","schedule");eq(st.value("SELECT state FROM visit WHERE id=?",id(v)),"CANCELLED");yes(st.requestVisit(a,"other")>0);rejected(()->st.acceptVisit(v,"owner"));});
 test("T020","D01,D02,D03",()->{long f=st.folder("visitor","후보");st.favorite(f,"visitor",home);eq(st.number("SELECT COUNT(*) FROM favorite WHERE folder=?",id(f)),1L);rejected(()->st.favorite(f,"visitor",home));});
 test("T021","D04,D03",()->{long f=st.folder("visitor","후보");st.renameFolder(f,"visitor","강서");eq(st.value("SELECT name FROM folder WHERE id=?",id(f)),"강서");rejected(()->st.renameFolder(f,"intruder","x"));st.favorite(f,"visitor",home);st.unfavorite(f,"visitor",home);eq(st.number("SELECT COUNT(*) FROM favorite WHERE folder=?",id(f)),0L);});
 test("T022","D02,D03",()->{st.folder("visitor","후보");rejected(()->st.folder("visitor","후보"));long f=st.folder("other","후보");rejected(()->st.favorite(f,"visitor",home));});
 test("T023","E01,E02,E03,E07",()->{long t=st.thread(home,"visitor","owner");st.send(t,"visitor","임장 문의");st.send(t,"owner","가능");eq(st.number("SELECT COUNT(*) FROM message WHERE thread=?",id(t)),2L);});
 test("T024","E02,E03,E07",()->{long t=st.thread(home,"visitor","owner");rejected(()->st.send(t,"intruder","x"));rejected(()->st.send(t,"visitor"," "));rejected(()->st.thread(home,"visitor","intruder"));});
 test("T025","E14",()->{long t=st.thread(home,"visitor","owner");st.block("owner","visitor");rejected(()->st.send(t,"visitor","blocked"));rejected(()->st.send(t,"owner","blocked"));});
 test("T026","C13,C14,N13,N15",()->{long c=st.contract(home,"tenant","landlord","agent",1000,65,10);eq(st.number("SELECT deposit FROM contract WHERE id=?",id(c)),1000L);eq(st.number("SELECT fee FROM contract WHERE id=?",id(c)),10L);eq(st.value("SELECT state FROM contract WHERE id=?",id(c)),"DRAFT");});
 test("T027","C13,N15",()->{rejected(()->st.contract(home,"landlord","landlord","agent",1000,65,10));rejected(()->st.contract(home,"tenant","landlord","agent",1000,65,-10));});
 test("T028","C15,N15,N16",()->{long c=st.contract(home,"tenant","landlord","agent",1000,65,10);st.consent(c,"tenant");rejected(()->st.approveContract(c,"agent"));st.consent(c,"landlord");rejected(()->st.approveContract(c,"intruder"));st.approveContract(c,"agent");eq(st.value("SELECT state FROM contract WHERE id=?",id(c)),"READY_FOR_EXTERNAL");});
 test("T029","C16",()->{long c=st.contract(home,"tenant","landlord","agent",1000,65,10);st.consent(c,"tenant");st.consent(c,"landlord");st.reviseContract(c,"agent",1000,70,10);eq(st.number("SELECT tenant_ok+landlord_ok FROM contract WHERE id=?",id(c)),0L);rejected(()->st.approveContract(c,"agent"));});
 test("T030","C17",()->{long c=st.contract(home,"tenant","landlord","agent",1000,65,10);rejected(()->st.cancelContract(c,"intruder"));st.cancelContract(c,"tenant");eq(st.value("SELECT state FROM contract WHERE id=?",id(c)),"CANCELLED");rejected(()->st.reviseContract(c,"agent",1000,70,10));});
 test("T031","N09,N10,N11,N12",()->{long w=st.wanted("visitor","HOME","강서",80,"LH");yes(st.propose(w,home,"owner")>0);rejected(()->st.propose(w,home,"owner"));rejected(()->st.propose(w,shop,"seller"));});
 test("T032","N11",()->{long w=st.wanted("visitor","HOME","강서",60,"LH");rejected(()->st.propose(w,home,"owner"));});
 test("T033","N06,N07",()->{long a=st.report(home,"owner","LIVING","채광"),b=st.report(shop,"seller","BUSINESS","시설");yes(a>0&&b>0);rejected(()->st.report(home,"visitor","LIVING","fake"));});
 test("T034","I03,N20",()->{long a=st.report(home,"visitor","CORRECTION","조건 오류");eq(st.value("SELECT state FROM report WHERE id=?",id(a)),"PENDING");rejected(()->st.report(home,"visitor","UNKNOWN","x"));});
 test("T035","N26,N29",()->{yes(st.report(home,"owner","INSPECTION","벽지")>0);yes(st.report(home,"owner","REPAIR","수도")>0);rejected(()->st.report(home,"visitor","REPAIR","x"));});
 test("T036","D01,C06,E01,N09",()->{long f=st.folder("visitor","후보");st.favorite(f,"visitor",home);long v=st.requestVisit(st.slot(home,"owner",time(2)),"visitor");long t=st.thread(home,"visitor","owner");st.send(t,"visitor","문의");st.wanted("visitor","HOME","강서",80,"LH");st.close();st=new PropertyStore(ctx);eq(st.number("SELECT COUNT(*) FROM favorite"),1L);eq(st.value("SELECT state FROM visit WHERE id=?",id(v)),"REQUESTED");eq(st.number("SELECT COUNT(*) FROM message"),1L);eq(st.number("SELECT COUNT(*) FROM wanted"),1L);});
 test("T037","E07,E08,B11,B12",()->{long a=st.thread(home,"visitor","owner"),b=st.thread(home,"visitor","landlord");yes(a!=b);rejected(()->st.thread(home,"visitor","fake"));st.send(b,"landlord","확인");eq(st.number("SELECT COUNT(*) FROM message WHERE thread=?",id(b)),1L);});
 test("T038","C13,N15",()->{rejected(()->st.contract(home,"tenant","owner","agent",1000,65,10));long c=st.contract(home,"tenant","landlord","agent",1000,65,10);rejected(()->st.consent(c,"owner"));eq(st.number("SELECT tenant_ok+landlord_ok FROM contract WHERE id=?",id(c)),0L);});
 test("T039","G13,C04",()->{long a=st.slot(home,"owner",time(2));java.util.concurrent.CountDownLatch go=new java.util.concurrent.CountDownLatch(1);java.util.concurrent.atomic.AtomicInteger result=new java.util.concurrent.atomic.AtomicInteger();Thread x=new Thread(()->{try{go.await();st.requestVisit(a,"visitor");result.incrementAndGet();}catch(Exception e){}});Thread y=new Thread(()->{try{go.await();st.blockSlot(a,"owner");result.incrementAndGet();}catch(Exception e){}});x.start();y.start();go.countDown();x.join(10000);y.join(10000);yes(!x.isAlive()&&!y.isAlive());eq(result.get(),1);eq(st.number("SELECT blocked FROM slot WHERE id=?",id(a))+st.number("SELECT COUNT(*) FROM visit WHERE slot=? AND state='REQUESTED'",id(a)),1L);});
 }finally{Bundle b=new Bundle();b.putString("stream","PROPERTY_CORE_SUMMARY|"+pass+"|"+fail+"\n");finish(fail==0?android.app.Activity.RESULT_OK:android.app.Activity.RESULT_CANCELED,b);}}
}

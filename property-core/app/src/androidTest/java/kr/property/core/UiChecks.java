package kr.property.core;
import android.app.*;
import android.content.*;
import android.graphics.Bitmap;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
public final class UiChecks {
 private final Instrumentation ins;private final Context ctx;private MainActivity a;private int pass,fail;
 interface Check {void run()throws Exception;}
 UiChecks(Instrumentation i){ins=i;ctx=i.getTargetContext();}
 private void main(Runnable r){final Throwable[] error={null};ins.runOnMainSync(()->{try{r.run();}catch(Throwable t){error[0]=t;}});if(error[0]!=null)throw new AssertionError(error[0]);ins.waitForIdleSync();}
 private View find(String tag){View v=a.getWindow().getDecorView().findViewWithTag(tag);if(v==null)throw new AssertionError("missing "+tag);return v;}
 private void click(String tag){main(()->{if(!find(tag).performClick())throw new AssertionError("click "+tag);});}
 private void set(String tag,String text){main(()->((EditText)find(tag)).setText(text));}
 private void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 private void contains(String text){main(()->check(has(a.getWindow().getDecorView(),text),"missing text "+text));}
 private boolean has(View v,String t){if(v instanceof TextView&&((TextView)v).getText().toString().contains(t))return true;if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++)if(has(g.getChildAt(i),t))return true;}return false;}
 private void absent(String tag){main(()->check(a.getWindow().getDecorView().findViewWithTag(tag)==null,"unexpected "+tag));}
 private void start(){if(a!=null){main(()->a.finish());a=null;}ctx.deleteDatabase("property-lab.db");Intent i=new Intent(ctx,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);a=(MainActivity)ins.startActivitySync(i);ins.waitForIdleSync();}
 private long count(String sql){try(PropertyStore st=new PropertyStore(ctx)){return st.number(sql);}}
 private void role(String r){click("nav_my");click("role_"+r);}
 private void screenshot(String id)throws Exception{Bitmap b=ins.getUiAutomation().takeScreenshot();if(b==null)throw new AssertionError("screenshot unavailable");File dir=new File(ctx.getFilesDir(),"ui-evidence");dir.mkdirs();try(FileOutputStream f=new FileOutputStream(new File(dir,id+".png"))){if(!b.compress(Bitmap.CompressFormat.PNG,100,f))throw new AssertionError("screenshot write");}b.recycle();}
 private void test(String id,String refs,Check c){String status="PASS",detail="ok";long time=System.currentTimeMillis();try{start();c.run();screenshot(id);pass++;}catch(Throwable e){status="FAIL";detail=e.toString().replace('|','/').replace('\n',' ');fail++;android.util.Log.e("PROPERTY_TEST",id,e);try{screenshot(id+"-failure");}catch(Exception ignored){}}String line="PROPERTY_UI|"+id+"|"+refs+"|"+status+"|"+(System.currentTimeMillis()-time)+"|"+detail;Bundle b=new Bundle();b.putString("stream",line+"\n");ins.sendStatus(0,b);}
 void run(){
  test("U001","A01,A02,A10,B01,B02",()->{contains("마곡 채광");click("shop");contains("홍대 1층 점포");absent("listing_1");click("listing_2");contains("180만원");contains("business · YES");});
  test("U002","A03,A04,A05,A08,A09,A10,K02,N01,N02,N03",()->{click("filters");set("region","강서");set("deposit","1000");set("rent","65");set("condition","LH");click("apply");contains("마곡 채광");absent("listing_3");click("listing_1");contains("내부 테스트 가상 상세 원문");click("nav_explore");click("filters");set("rent","64");click("apply");contains("조건에 맞는 매물이 없습니다.");});
  test("U003","D01,D02,D03,D04",()->{click("listing_1");click("save");click("folder_1");contains("마곡 채광");set("rename","강서 후보");click("rename_apply");contains("강서 후보");check(count("SELECT COUNT(*) FROM favorite")==1,"save");click("remove_1");absent("listing_1");check(count("SELECT COUNT(*) FROM favorite")==0,"remove");});
  test("U004","C01,C02,C04,C05,C06,C07,G22",()->{click("listing_1");click("slot");click("slot_1");click("visit_1");contains("REQUESTED");role("owner");click("nav_visits");click("visit_1");click("confirm_visit");contains("CONFIRMED");check(count("SELECT COUNT(*) FROM visit WHERE state='CONFIRMED'")==1,"confirmation");});
  test("U005","C08,C09,C18",()->{click("listing_1");click("slot");click("slot_1");click("visit_1");click("move_2");contains("REQUESTED");check(count("SELECT slot FROM visit WHERE id=1")==2,"move");click("cancel_visit");contains("CANCELLED");check(count("SELECT COUNT(*) FROM visit WHERE state='CANCELLED'")==1,"cancel");});
  test("U006","E01,E02,E03,E07,E08,B11,B12",()->{click("listing_1");click("contact_owner");set("message","임장 문의");click("send");contains("임장 문의");click("nav_explore");click("listing_1");click("contact_landlord");set("message","계약 문의");click("send");role("landlord");click("nav_inbox");click("thread_2");contains("계약 문의");set("message","확인했습니다");click("send");contains("확인했습니다");check(count("SELECT COUNT(*) FROM message")==3,"stored messages");});
  test("U007","E14",()->{click("listing_1");click("contact_owner");click("block");set("message","차단 테스트");click("send");main(()->check(has(a.getWindow().getDecorView(),"차단 테스트"),"input retained"));check(count("SELECT COUNT(*) FROM message")==0,"blocked message");check(count("SELECT COUNT(*) FROM blocked")==1,"block stored");});
  test("U008","C13,C14,C15,N13,N15,N16",()->{click("listing_1");click("contract");set("contract_fee","10");click("create_contract");contains("DRAFT");click("consent");role("landlord");click("contracts");click("contract_1");click("consent");role("agent");click("contracts");click("contract_1");click("approve_contract");contains("READY_FOR_EXTERNAL");contains("실제 계약 체결 아님");check(count("SELECT COUNT(*) FROM contract WHERE state='READY_FOR_EXTERNAL'")==1,"approval");});
  test("U009","C16,C17",()->{click("listing_1");click("contract");click("create_contract");click("consent");role("agent");click("contracts");click("contract_1");set("revise_rent","70");click("revise_contract");contains("월세 70");contains("임차인 확인 0");click("cancel_contract");contains("CANCELLED");});
  test("U010","F01,F07,G01,G02,G03,G05,G07,G10,G17,G18,G19,G20",()->{role("owner");click("manage");click("create_listing");set("listing_region","부산");set("listing_title","검증용 신규 주택");set("listing_rent","50");click("create");contains("DRAFT");click("publish");contains("PUBLIC");click("pause");contains("PAUSED");click("close");contains("CLOSED");});
  test("U011","G08,G09,G11,G12,N03",()->{role("owner");click("manage");click("manage_1");set("cond_source","조건 수정 원문");set("cond_state","NO");click("update_condition");check(count("SELECT COUNT(*) FROM condition WHERE id=1 AND name='LH' AND value='NO'")==1,"condition");click("add_slot");check(count("SELECT COUNT(*) FROM slot WHERE listing=1")==3,"slot");});
  test("U012","N09,N10,N11,N12",()->{click("wanted");set("wanted_region","강서");click("post_wanted");click("wanted_1");role("owner");click("nav_explore");click("wanted");click("wanted_1");click("propose_1");contains("마곡 채광");check(count("SELECT COUNT(*) FROM proposal")==1,"proposal");});
  test("U013","I03,N20",()->{click("listing_1");click("report");set("report_body","LH 조건 확인 필요");click("submit_report");contains("정정 요청이 접수되었습니다.");check(count("SELECT COUNT(*) FROM report WHERE state='PENDING'")==1,"report");});
  test("U014","D01,E01,C06",()->{click("listing_1");click("save");click("nav_explore");click("listing_1");click("slot");click("slot_1");click("nav_explore");click("listing_1");click("contact_owner");set("message","저장 확인");click("send");main(()->a.finish());a=(MainActivity)ins.startActivitySync(new Intent(ctx,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));ins.waitForIdleSync();click("nav_inbox");click("thread_1");contains("저장 확인");click("nav_visits");contains("REQUESTED");click("nav_favorites");click("folder_1");contains("마곡 채광");});
  if(a!=null)main(()->a.finish());Bundle b=new Bundle();b.putString("stream","PROPERTY_UI_SUMMARY|"+pass+"|"+fail+"\n");ins.finish(fail==0?Activity.RESULT_OK:Activity.RESULT_CANCELED,b);
 }
}

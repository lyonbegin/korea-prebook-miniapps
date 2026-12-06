package kr.property.mockup;
import android.app.*;
import android.content.*;
import android.os.*;
import android.graphics.Bitmap;
import android.widget.Button;
import java.io.*;
import java.util.*;
public final class RouteRunner extends Instrumentation{
 @Override public void onCreate(Bundle b){super.onCreate(b);start();}
 void yes(boolean v,String msg){if(!v)throw new AssertionError(msg);}
 void report(String s){Bundle b=new Bundle();b.putString("stream",s+"\n");sendStatus(0,b);}
 @Override public void onStart(){int pass=0,edges=0;try{
  Context ctx=getTargetContext();Intent i=new Intent(ctx,MainActivity.class);i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
  MainActivity a=(MainActivity)startActivitySync(i);waitForIdleSync();
  yes(a.order.size()==1523,"route count");yes(a.routes.size()==1523,"unique route count");
  ArrayList<String> ids=new ArrayList<>(a.order);
  for(String id:ids){final int[] edge={0};runOnMainSync(()->{
   a.history.clear();a.show(id,false);yes(a.heading.isShown() && a.heading.getWindowToken()!=null,"screen attached "+id);yes(("route:"+id).contentEquals(a.heading.getContentDescription()),"wrong screen "+id);
   yes(a.heading.getText().toString().equals(a.routes.get(id).optString("title")),"wrong title "+id);
   int index=ids.indexOf(id);
   if(index+1<ids.size()){a.next.performClick();yes(a.current.equals(ids.get(index+1)),"next "+id);a.back.performClick();yes(a.current.equals(id),"back "+id);edge[0]++;}
  });pass++;edges+=edge[0];report("MOCKUP_ROUTE|"+id+"|PASS");}
  // All declared relationship buttons: actual onClick and back.
  int relationship=0;
  for(String id:ids){final int[] c={0};runOnMainSync(()->{a.history.clear();a.show(id,false);ArrayList<String> linked=new ArrayList<>(a.links.keySet());for(String target:linked){Button b=a.links.get(target);yes(b.performClick(),"click "+id+" "+target);yes(a.current.equals(target),"target "+target);a.back.performClick();yes(a.current.equals(id),"back "+id);c[0]++;}});relationship+=c[0];}
  runOnMainSync(()->{a.show("A01",false);a.catalog.performClick();yes(a.current.equals("@catalog"),"catalog");a.back.performClick();yes(a.current.equals("A01"),"catalog back");});
  // Representative real emulator screenshots, no original assets.
  for(String id:new String[]{"A01","A08","B01","B02","C01","D01","E01","F01","G01","H01","I01","J01","K01","N01","P05","Q02","REF-X001","REF-N001","REF-M001"}){
   runOnMainSync(()->a.show(id,false));waitForIdleSync();SystemClock.sleep(120);Bitmap bm=getUiAutomation().takeScreenshot();yes(bm!=null,"screenshot "+id);
   try(FileOutputStream f=ctx.openFileOutput("screen-"+id+".png",Context.MODE_PRIVATE)){bm.compress(Bitmap.CompressFormat.PNG,85,f);}bm.recycle();
  }
  report("MOCKUP_SUMMARY|"+pass+"|"+edges+"|"+relationship+"|19|PASS");Bundle b=new Bundle();b.putString("stream","All screen navigation tests passed.\n");finish(Activity.RESULT_OK,b);
 }catch(Throwable t){report("MOCKUP_FAILED|"+pass+"|"+t);Bundle b=new Bundle();b.putString("stream",android.util.Log.getStackTraceString(t));finish(Activity.RESULT_CANCELED,b);}}
}

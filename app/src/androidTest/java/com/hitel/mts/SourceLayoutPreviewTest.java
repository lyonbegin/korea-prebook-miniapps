package com.hitel.mts;

import android.content.Context;
import android.widget.LinearLayout;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
import java.io.*;
import java.util.zip.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

@RunWith(AndroidJUnit4.class)
public final class SourceLayoutPreviewTest {
    @Test public void ordinaryXmlRendersNativeViews() {
        try(ActivityScenario<MainActivity> a=ActivityScenario.launch(MainActivity.class)){
            a.onActivity(activity -> {
                String xml="<LinearLayout xmlns:android=\"http://schemas.android.com/apk/res/android\" android:orientation=\"vertical\"><TextView android:text=\"Fixture\"/><Button android:text=\"Confirm\"/></LinearLayout>";
                SourceLayoutPreview.Result r=new SourceLayoutPreview(activity,p -> "").render(xml);
                assertEquals("",r.error);assertEquals(3,r.nodes);assertTrue(r.view instanceof LinearLayout);
                LinearLayout root=(LinearLayout)r.view;
                assertEquals("Fixture",((TextView)root.getChildAt(0)).getText().toString());
                assertEquals("Confirm",((TextView)root.getChildAt(1)).getText().toString());
                assertFalse(root.getChildAt(1).isEnabled());
            });
        }
    }
    @Test public void lostAttributesAreCountedNotGuessed() {
        try(ActivityScenario<MainActivity> a=ActivityScenario.launch(MainActivity.class)){
            a.onActivity(activity -> {
                SourceLayoutPreview.Result r=new SourceLayoutPreview(activity,p -> "").render("<LinearLayout =\"fill_parent\"><TextView =\"unknown\"/></LinearLayout>");
                assertEquals("",r.error);assertEquals(2,r.unknownAttributes);assertEquals(2,r.nodes);
            });
        }
    }
    @Test public void previewsRealLayoutFromEachOfSevenOriginalApps() throws Exception {
        Context ctx=ApplicationProvider.getApplicationContext();
        Map<String,String> examples=new LinkedHashMap<>();
        try(ZipInputStream z=new ZipInputStream(ctx.getAssets().open("mts-original-xml-source.zip"))){
            for(ZipEntry e;(e=z.getNextEntry())!=null;){
                String name=e.getName();
                if(!name.contains("/res/layout/")||!name.endsWith(".xml"))continue;
                String app=name.split("/")[0];
                if(examples.containsKey(app))continue;
                ByteArrayOutputStream b=new ByteArrayOutputStream();
                byte[] buf=new byte[8192];for(int n;(n=z.read(buf))!=-1;)b.write(buf,0,n);
                examples.put(app,new String(b.toByteArray(),StandardCharsets.UTF_8));
            }
        }
        assertEquals(7,examples.size());
        try(ActivityScenario<MainActivity> a=ActivityScenario.launch(MainActivity.class)){
            a.onActivity(activity -> {
                for(Map.Entry<String,String> e:examples.entrySet()){
                    SourceLayoutPreview.Result r=new SourceLayoutPreview(activity,p -> "").render(e.getValue());
                    assertNotNull(e.getKey()+": "+r.error,r.view);
                    assertTrue(e.getKey(),r.nodes>0);
                }
            });
        }
    }
    // Audit every registered layout, including qualifiers and split duplicates.
    @Test public void auditEveryRegisteredLayout() throws Exception {
        Context ctx=ApplicationProvider.getApplicationContext();
        File archive=File.createTempFile("mts-audit-", ".zip",ctx.getCacheDir());
        try(InputStream in=ctx.getAssets().open("mts-original-xml-source.zip");OutputStream out=new FileOutputStream(archive)){
            byte[] b=new byte[65536];for(int n;(n=in.read(b))!=-1;)out.write(b,0,n);
        }
        String output=androidx.test.platform.app.InstrumentationRegistry.getArguments().getString("additionalTestOutputDir");
        File dir=output==null?ctx.getExternalFilesDir(null):new File(output);
        assertNotNull(dir);assertTrue(dir.isDirectory()||dir.mkdirs());
        Map<String,Integer> apps=new TreeMap<>();
        int total=0,failed=0,approximate=0;
        try(ZipFile zip=new ZipFile(archive);
            BufferedReader catalog=new BufferedReader(new InputStreamReader(new GZIPInputStream(ctx.getAssets().open("mts-source-ui-catalog.jsonl.gz")),StandardCharsets.UTF_8));
            PrintWriter report=new PrintWriter(new OutputStreamWriter(new FileOutputStream(new File(dir,"mts-all-layout-audit.csv")),StandardCharsets.UTF_8));
            ActivityScenario<MainActivity> scenario=ActivityScenario.launch(MainActivity.class)){
            report.println("id,app,split,path,status,nodes,unknown_attributes,substitutes,unresolved,error");
            for(String line;(line=catalog.readLine())!=null;){
                org.json.JSONObject row=new org.json.JSONObject(line);
                if(!"XML".equals(row.optString("type"))||!"layout".equals(row.optString("kind")))continue;
                final String app=row.getString("app"),split=row.getString("split"),path=row.getString("title");
                final String prefix=app+"/"+split+"/";
                total++;apps.merge(app,1,Integer::sum);
                String source=readZip(zip,prefix+path);
                final SourceLayoutPreview.Result[] result=new SourceLayoutPreview.Result[1];
                if(source!=null)scenario.onActivity(activity -> result[0]=new SourceLayoutPreview(activity,p -> {
                    String value=readZip(zip,prefix+p);return value==null?"":value;
                }).render(source));
                SourceLayoutPreview.Result r=result[0];
                String status,error;
                if(r==null||r.view==null){failed++;status="FAIL";error=r==null?"Missing raw XML":r.error;}
                else {status=(r.unknownAttributes+r.substitutes+r.unresolved)>0?"APPROXIMATE":"STRUCTURE_RENDERED";error="";if("APPROXIMATE".equals(status))approximate++;}
                report.println(csv(row.getString("id"))+","+csv(app)+","+csv(split)+","+csv(path)+","+status+","+
                    (r==null?0:r.nodes)+","+(r==null?0:r.unknownAttributes)+","+(r==null?0:r.substitutes)+","+(r==null?0:r.unresolved)+","+csv(error));
                if(total%100==0){report.flush();android.util.Log.i("MTS_LAYOUT_AUDIT","processed="+total+" failed="+failed);}
            }
            report.flush();assertFalse("CSV write failed",report.checkError());
        } finally {archive.delete();}
        android.util.Log.i("MTS_LAYOUT_AUDIT","total="+total+" failed="+failed+" approximate="+approximate+" apps="+apps);
        assertEquals("All seven source apps must be represented",7,apps.size());
        assertEquals("Expected complete registered layout inventory",6766,total);
        assertEquals("Every registered layout must produce a view; see mts-all-layout-audit.csv",0,failed);
    }
    private static String readZip(ZipFile zip,String path){
        ZipEntry entry=zip.getEntry(path);if(entry==null)return null;
        try(InputStream in=zip.getInputStream(entry);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];for(int n;(n=in.read(buf))!=-1;)out.write(buf,0,n);
            return new String(out.toByteArray(),StandardCharsets.UTF_8);
        }catch(IOException e){throw new java.io.UncheckedIOException(e);}
    }
    private static String csv(String v){return "\""+v.replace("\"","\"\"")+"\"";}

}

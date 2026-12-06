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
}

package com.hitel.mts;

import android.content.Context;
import android.content.ContextWrapper;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.res.AssetManager;
import android.content.res.Resources;
import android.content.res.XmlResourceParser;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import org.json.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

/** Read-only framework inflation from original compiled resources. Never loads foreign app code. */
final class OriginalResourcePreview {
    private static final Map<String, Source> SOURCES=new HashMap<>();
    private static final Set<String> APPS=new HashSet<>(Arrays.asList("toss","tradingview","tickeron","zulutrade","investing","simplywallst","therich"));
    static final class Result {
        final View view; final String error;
        Result(View view,String error){this.view=view;this.error=error;}
    }
    private static final class Source {
        final Resources resources; final String pkg; final int theme;
        Source(Resources r,String p,int t){resources=r;pkg=p;theme=t;}
    }
    private static byte[] read(InputStream in)throws IOException{
        try(InputStream input=in;ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[65536];for(int n;(n=input.read(b))!=-1;)out.write(b,0,n);return out.toByteArray();
        }
    }
    private static synchronized Source source(Context ctx,String app)throws Exception{
        if(!APPS.contains(app))throw new IllegalArgumentException("Unknown source");
        if(SOURCES.containsKey(app))return SOURCES.get(app);
        JSONObject index=new JSONObject(new String(read(ctx.getAssets().open("original-ui/index.json")),StandardCharsets.UTF_8));
        JSONArray containers=index.getJSONObject(app).getJSONArray("containers");
        File dir=new File(ctx.getCacheDir(),"original-ui/"+app);
        if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException("Cache directory unavailable");
        ApplicationInfo base=null;List<String> splits=new ArrayList<>();
        for(int i=0;i<containers.length();i++){
            JSONObject row=containers.getJSONObject(i);
            String asset=row.getString("asset");
            if(!asset.matches(app+"/[a-zA-Z0-9_.-]+\\.apk"))throw new IOException("Invalid resource asset path");
            File file=new File(dir,new File(asset).getName());
            File tmp=new File(dir,file.getName()+".part");
            MessageDigest sha=MessageDigest.getInstance("SHA-256");
            try(InputStream in=ctx.getAssets().open("original-ui/"+asset);OutputStream out=new FileOutputStream(tmp)){
                byte[] b=new byte[65536];for(int n;(n=in.read(b))!=-1;){sha.update(b,0,n);out.write(b,0,n);}
            }
            StringBuilder hex=new StringBuilder();for(byte b:sha.digest())hex.append(String.format(Locale.ROOT,"%02x",b&255));
            if(!hex.toString().equals(row.getString("sha256"))){tmp.delete();throw new IOException("Resource checksum mismatch");}
            if(!tmp.renameTo(file)){tmp.delete();throw new IOException("Cannot publish resource cache");}
            PackageInfo info=ctx.getPackageManager().getPackageArchiveInfo(file.getAbsolutePath(),0);
            if(info!=null&&info.applicationInfo!=null&&base==null){
                base=info.applicationInfo;base.sourceDir=file.getAbsolutePath();base.publicSourceDir=file.getAbsolutePath();
            }else splits.add(file.getAbsolutePath());
        }
        if(base==null)throw new IOException("No readable base resource manifest");
        base.splitSourceDirs=splits.toArray(new String[0]);base.splitPublicSourceDirs=base.splitSourceDirs;
        Resources res=ctx.getPackageManager().getResourcesForApplication(base);
        Source result=new Source(res,base.packageName,base.theme);SOURCES.put(app,result);return result;
    }
    static Result inflate(Context host,String app,String resourceId,String path){
        try{
            Source source=source(host,app);int id=0;
            try{String s=resourceId.trim().replaceFirst("^@","");if(s.startsWith("0x"))id=(int)Long.parseLong(s.substring(2),16);else if(s.matches("[0-9]+"))id=(int)Long.parseLong(s);}catch(NumberFormatException ignored){}
            boolean layout=false;
            if(id!=0)try{layout="layout".equals(source.resources.getResourceTypeName(id));}catch(Resources.NotFoundException ignored){}
            if(!layout){
                String filename=new File(path).getName().replaceFirst("\\.xml$","");
                id=source.resources.getIdentifier(filename,"layout",source.pkg);
            }
            if(id==0)throw new Resources.NotFoundException("No compiled layout ID: "+path);
            Resources.Theme theme=source.resources.newTheme();
            if(source.theme!=0)theme.applyStyle(source.theme,true);
            Context wrapper=new ContextWrapper(host){
                @Override public Resources getResources(){return source.resources;}
                @Override public AssetManager getAssets(){return source.resources.getAssets();}
                @Override public Resources.Theme getTheme(){return theme;}
                @Override public String getPackageName(){return source.pkg;}
            };
            LayoutInflater inflater=new FrameworkOnlyInflater(wrapper);
            inflater.setFilter(clazz -> clazz.getClassLoader()==View.class.getClassLoader() &&
                (clazz.getName().startsWith("android.widget.")||clazz.getName().startsWith("android.view.")) &&
                !clazz.getName().equals("android.view.SurfaceView")&&!clazz.getName().equals("android.view.TextureView"));
            try(XmlResourceParser xml=source.resources.getLayout(id)){
                View v=inflater.inflate(xml,null,false);removeActions(v);return new Result(v,"");
            }
        }catch(Exception|LinkageError e){return new Result(null,e.getClass().getSimpleName()+": "+e.getMessage());}
    }
    private static void removeActions(View v){
        v.setOnClickListener(null);v.setOnLongClickListener(null);v.setFocusable(false);
        if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++)removeActions(g.getChildAt(i));}
    }
    private static final class FrameworkOnlyInflater extends LayoutInflater{
        FrameworkOnlyInflater(Context c){super(c);}
        @Override public LayoutInflater cloneInContext(Context c){return new FrameworkOnlyInflater(c);}
        @Override protected View onCreateView(String name,android.util.AttributeSet attrs)throws ClassNotFoundException{
            for(String prefix:new String[]{"android.widget.","android.view."}){
                try{return createView(name,prefix,attrs);}catch(ClassNotFoundException ignored){}
            }
            throw new ClassNotFoundException(name);
        }
    }
}

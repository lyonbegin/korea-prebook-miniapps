package com.hitel.mts;

import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import android.util.Xml;
import org.xmlpull.v1.XmlPullParser;
import java.io.StringReader;
import java.util.*;
import java.util.regex.Pattern;

/** Read-only preview of decoded XML; never instantiates foreign classes or executes handlers. */
final class SourceLayoutPreview {
    interface Resolver { String read(String path); }
    static final class Result {
        final View view; final int nodes, unknownAttributes, substitutes, unresolved;
        final String error;
        Result(View v,int n,int u,int s,int r,String e){view=v;nodes=n;unknownAttributes=u;substitutes=s;unresolved=r;error=e;}
    }
    private static final Pattern MISSING = Pattern.compile("\\s+=(?=\\s*[\"'])");
    private static final String ANDROID="http://schemas.android.com/apk/res/android";
    private final Context c;
    private final Resolver resolver;
    private final Map<String,String> strings=new HashMap<>();
    private int nodes, unknown, substitutes, unresolved;
    private final Set<String> includes=new HashSet<>();
    private static final int LIMIT=1200;
    private static final class Node {
        final String tag; final Map<String,String> attrs=new LinkedHashMap<>(); final List<Node> children=new ArrayList<>();
        Node(String t){tag=t;}
        String attr(String k){return attrs.getOrDefault(k,"");}
    }
    SourceLayoutPreview(Context c,Resolver resolver){this.c=c;this.resolver=resolver;}
    Result render(String source){
        try{
            Node root=parse(source);
            loadStrings("res/values/strings.xml");
            if ("ko".equals(Locale.getDefault().getLanguage())) loadStrings("res/values-ko/strings.xml");
            View v=build(root,0);
            return new Result(v,nodes,unknown,substitutes,unresolved,"");
        }catch(Exception e){return new Result(null,nodes,unknown,substitutes,unresolved,e.getClass().getSimpleName()+": "+e.getMessage());}
    }
    private void loadStrings(String path){
        try{
            XmlPullParser p=Xml.newPullParser(); p.setInput(new StringReader(resolver.read(path)));
            for(int e=p.next();e!=XmlPullParser.END_DOCUMENT;e=p.next()){
                if(e==XmlPullParser.START_TAG && "string".equals(p.getName())){
                    String key=p.getAttributeValue(null,"name");
                    try{String val=p.nextText();if(key!=null)strings.put(key,val);}catch(Exception ignored){}
                }
            }
        }catch(Exception ignored){}
    }
    private Node parse(String source) throws Exception {
        java.util.regex.Matcher m=MISSING.matcher(source);
        StringBuffer buf=new StringBuffer(); int index=0;
        while(m.find()){m.appendReplacement(buf," lost_attr_"+(++index)+"=");}
        m.appendTail(buf); unknown+=index;
        XmlPullParser p=Xml.newPullParser();
        p.setFeature(XmlPullParser.FEATURE_PROCESS_NAMESPACES,true);
        p.setInput(new StringReader(buf.toString()));
        ArrayDeque<Node> stack=new ArrayDeque<>(); Node root=null;
        int count=0;
        for(int e=p.next();e!=XmlPullParser.END_DOCUMENT;e=p.next()){
            if(e==XmlPullParser.START_TAG){
                if(++count>LIMIT || stack.size()>64) throw new IllegalArgumentException("preview size limit");
                Node n=new Node(p.getName());
                for(int i=0;i<p.getAttributeCount();i++){
                    String ns=p.getAttributeNamespace(i);
                    String key=p.getAttributeName(i);
                    if(ANDROID.equals(ns) || ns==null || ns.isEmpty()) n.attrs.put(key,p.getAttributeValue(i));
                    else n.attrs.putIfAbsent(key,p.getAttributeValue(i));
                }
                if(stack.isEmpty())root=n;else stack.peek().children.add(n);
                stack.push(n);
            }else if(e==XmlPullParser.END_TAG && !stack.isEmpty())stack.pop();
        }
        if(root==null)throw new IllegalArgumentException("no root element");
        return root;
    }
    private int dp(float x){return Math.round(x*c.getResources().getDisplayMetrics().density);}
    private int dim(String x,int fallback){
        if("match_parent".equals(x)||"fill_parent".equals(x))return -1;
        if("wrap_content".equals(x))return -2;
        try{if(x.endsWith("dp")||x.endsWith("dip")||x.endsWith("sp"))return Math.max(0,dp(Float.parseFloat(x.replaceAll("(dp|dip|sp)$",""))));if(x.endsWith("px"))return Math.max(0,Math.round(Float.parseFloat(x.substring(0,x.length()-2))));if("0".equals(x))return 0;}catch(Exception ignored){}
        return fallback;
    }
    private String resolve(String v){
        if(v.startsWith("@string/")){String s=strings.get(v.substring(8));if(s!=null)return s;unresolved++;}
        else if(v.startsWith("@")||v.startsWith("?"))unresolved++;
        return v;
    }
    private int color(String v,int fallback){try{return Color.parseColor(v);}catch(Exception e){return fallback;}}
    private TextView placeholder(String title){
        TextView t=new TextView(c);t.setText(title);t.setTextSize(12);t.setTextColor(0xff667085);
        t.setPadding(dp(8),dp(8),dp(8),dp(8));GradientDrawable d=new GradientDrawable();
        d.setColor(0xfff3f5f8);d.setStroke(dp(1),0xffd6dae2);t.setBackground(d);return t;
    }
    private String simple(String tag){int p=tag.lastIndexOf('.');return p<0?tag:tag.substring(p+1);}
    private View build(Node n,int depth)throws Exception{
        if(++nodes>LIMIT||depth>64)throw new IllegalArgumentException("preview size limit");
        String tag=simple(n.tag);
        if("include".equals(tag)){
            String ref=n.attr("layout");
            if(ref.startsWith("@layout/")&&includes.add(ref)){
                try{return build(parse(resolver.read("res/layout/"+ref.substring(8)+".xml")),depth+1);}
                catch(Exception ignored){}finally{includes.remove(ref);}
            }
            substitutes++;return placeholder("include "+ref);
        }
        View v;
        switch(tag){
            case "TextView": case "CheckedTextView": v=new TextView(c);break;
            case "Button": v=new Button(c);break;
            case "EditText": v=new EditText(c);break;
            case "CheckBox": v=new CheckBox(c);break;
            case "RadioButton": v=new RadioButton(c);break;
            case "Switch": v=new Switch(c);break;
            case "ProgressBar": v=new ProgressBar(c);break;
            case "SeekBar": v=new SeekBar(c);break;
            case "ImageView": case "ImageButton": substitutes++;v=placeholder("이미지 "+n.attr("src"));break;
            case "Space":case "View":v=new View(c);break;
            case "FrameLayout":case "LinearLayout":case "RadioGroup":case "merge":
            case "RelativeLayout":case "ConstraintLayout":case "ScrollView":
            case "NestedScrollView":case "HorizontalScrollView":
                if(!"LinearLayout".equals(tag)&&!"RadioGroup".equals(tag)&&!"merge".equals(tag))substitutes++;
                LinearLayout l=new LinearLayout(c);l.setOrientation("horizontal".equals(n.attr("orientation"))?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);v=l;break;
            default:
                substitutes++;
                if(n.children.isEmpty())v=placeholder(tag+" "+n.attr("id"));
                else {LinearLayout group=new LinearLayout(c);group.setOrientation(LinearLayout.VERTICAL);group.addView(placeholder(tag));v=group;}
        }
        if(v instanceof TextView){
            TextView t=(TextView)v;
            String val=n.attr("text");
            if(!val.isEmpty())t.setText(resolve(val));
            if(v instanceof EditText&&!n.attr("hint").isEmpty())t.setHint(resolve(n.attr("hint")));
            String size=n.attr("textSize");
            try{if(size.endsWith("sp")||size.endsWith("dp"))t.setTextSize(Float.parseFloat(size.substring(0,size.length()-2)));}catch(Exception ignored){}
            t.setTextColor(color(n.attr("textColor"),0xff18202d));
            if("center".equals(n.attr("gravity")))t.setGravity(Gravity.CENTER);
        }
        if(n.attr("background").startsWith("#"))v.setBackgroundColor(color(n.attr("background"),Color.TRANSPARENT));
        int padding=dim(n.attr("padding"),0);
        v.setPadding(dim(n.attr("paddingLeft"),padding),dim(n.attr("paddingTop"),padding),dim(n.attr("paddingRight"),padding),dim(n.attr("paddingBottom"),padding));
        if("gone".equals(n.attr("visibility")))v.setVisibility(View.GONE);
        if("invisible".equals(n.attr("visibility")))v.setVisibility(View.INVISIBLE);
        v.setEnabled(false);
        if(v instanceof LinearLayout){
            LinearLayout group=(LinearLayout)v;
            for(Node child:n.children){
                View cv=build(child,depth+1);
                int w=dim(child.attr("layout_width"),-1),h=dim(child.attr("layout_height"),-2);
                float weight=0;try{weight=Float.parseFloat(child.attr("layout_weight"));}catch(Exception ignored){}
                LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(w,h,Math.max(0,weight));
                int margin=dim(child.attr("layout_margin"),0);
                lp.setMargins(dim(child.attr("layout_marginLeft"),margin),dim(child.attr("layout_marginTop"),margin),dim(child.attr("layout_marginRight"),margin),dim(child.attr("layout_marginBottom"),margin));
                group.addView(cv,lp);
            }
        }
        return v;
    }
}

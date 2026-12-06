package kr.property.mockup;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.*;
import android.widget.*;
import android.text.*;
import org.json.*;
import java.util.*;
import java.io.*;

public final class MainActivity extends Activity {
  static final int INK=Color.rgb(26,46,57), TEAL=Color.rgb(0,108,103), BG=Color.rgb(244,247,248);
  final LinkedHashMap<String,JSONObject> routes=new LinkedHashMap<>();
  final ArrayList<String> order=new ArrayList<>();
  final ArrayDeque<String> history=new ArrayDeque<>();
  String current="",filter="",query="";
  int listPage=0; LinearLayout root,body,list; TextView heading; Button back, next,prev, catalog;
  final Map<String,Button> links=new LinkedHashMap<>();
  @Override public void onCreate(Bundle b){super.onCreate(b);try(InputStream in=getAssets().open("routes.json")){
    ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] buf=new byte[8192];int n;
    while((n=in.read(buf))!=-1)out.write(buf,0,n);
    JSONArray a=new JSONArray(out.toString("UTF-8"));for(int i=0;i<a.length();i++){JSONObject p=a.getJSONObject(i);String id=p.getString("id");routes.put(id,p);order.add(id);}
  }catch(Exception e){throw new RuntimeException(e);}String requested=getIntent().getStringExtra("route");show(routes.containsKey(requested)?requested:"A01",false);}
  @Override protected void onNewIntent(Intent i){super.onNewIntent(i);String id=i.getStringExtra("route");if(routes.containsKey(id))show(id,true);}
  int dp(float v){return (int)(v*getResources().getDisplayMetrics().density+.5f);}
  LinearLayout col(){LinearLayout x=new LinearLayout(this);x.setOrientation(LinearLayout.VERTICAL);return x;}
  LinearLayout row(){LinearLayout x=new LinearLayout(this);x.setOrientation(LinearLayout.HORIZONTAL);return x;}
  TextView text(String s,int size,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextColor(INK);t.setTextSize(size);if(bold)t.setTypeface(null,Typeface.BOLD);t.setPadding(dp(2),dp(6),dp(2),dp(6));return t;}
  Button button(String label,Runnable action){Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextColor(TEAL);b.setOnClickListener(v->action.run());return b;}
  void add(LinearLayout p,View v){p.addView(v,new LinearLayout.LayoutParams(-1,-2));}
  void weight(LinearLayout p,View v){p.addView(v,new LinearLayout.LayoutParams(0,-2,1));}
  LinearLayout card(String title){LinearLayout c=col();c.setPadding(dp(12),dp(8),dp(12),dp(8));c.setBackgroundColor(Color.WHITE);add(c,text(title,17,true));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(0,dp(7),0,dp(7));body.addView(c,p);return c;}
  void base(String title){root=col();root.setBackgroundColor(BG);root.setPadding(dp(12),dp(8),dp(12),dp(8));LinearLayout top=row();back=button("뒤로",()->goBack());catalog=button("전체 화면",()->openCatalog(true));weight(top,back);weight(top,catalog);add(root,top);heading=text(title,24,true);add(root,heading);ScrollView scroll=new ScrollView(this);body=col();scroll.addView(body);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));setContentView(root);}
  void show(String id,boolean push){if(!routes.containsKey(id))return;if(push&&!current.isEmpty()&&!current.equals(id))history.push(current);current=id;links.clear();JSONObject p=routes.get(id);
    base(p.optString("title"));heading.setContentDescription("route:"+id);add(body,text(id+"  ·  "+p.optString("group"),13,true));
    add(body,text("FPO · 화면 표시/이동 확인용 · 실제 기능 미연동",12,false));
    if("product".equals(p.optString("kind")))product(p);else reference(p);
    JSONArray a=p.optJSONArray("links"),s=p.optJSONArray("sources");
    if(a!=null&&a.length()>0){LinearLayout c=card("관련 화면");for(int i=0;i<a.length();i++)link(c,a.optString(i));}
    if(s!=null&&s.length()>0){LinearLayout c=card("원본 분석 후보 (별도 화면)");for(int i=0;i<s.length();i++)link(c,s.optString(i));}
    LinearLayout nav=row();int ix=order.indexOf(id);prev=button("이전 "+(ix+1)+"/"+order.size(),()->{if(ix>0)show(order.get(ix-1),true);});next=button("다음",()->{if(ix+1<order.size())show(order.get(ix+1),true);});prev.setEnabled(ix>0);next.setEnabled(ix+1<order.size());weight(nav,prev);weight(nav,next);add(root,nav);
    if("product".equals(p.optString("kind"))){LinearLayout menu=row();for(String[] item:new String[][]{{"A01","탐색"},{"D01","찜"},{"C06","임장"},{"E01","문의"},{"F01","MY"}})weight(menu,button(item[1],()->show(item[0],true)));add(root,menu);}
  }
  void link(LinearLayout box,String id){JSONObject t=routes.get(id);if(t==null)return;Button b=button(t.optString("title")+"  ·  "+id,()->show(id,true));links.put(id,b);add(box,b);}
  void reference(JSONObject p){LinearLayout c=card("발견된 원본 식별자");add(c,text(p.optString("title"),14,false));add(c,text(p.optString("description"),14,false));add(c,text(p.optString("reference"),13,false));JSONObject roles=p.optJSONObject("roles");if(roles!=null&&roles.length()>0){LinearLayout r=card("관찰된 XML 영역");Iterator<String> keys=roles.keys();while(keys.hasNext()){String k=keys.next();add(r,text(k+"  "+roles.optInt(k),16,false));}add(r,text("요소 "+p.optInt("nodes")+"개",13,false));}}
  void product(JSONObject p){String title=p.optString("title"), action=p.optString("description"), id=p.optString("id");LinearLayout c=card("화면 내용");add(c,text(action,16,false));
    if(id.equals("A01")||id.equals("A10")||id.equals("Q01")||title.contains("목록")||title.contains("게시판")||title.contains("탐색")||title.contains("추천")||title.contains("컬렉션")){
      EditText e=new EditText(this);e.setHint("검색 조건 (예시)");add(c,e);for(String s:new String[]{"주거 · LH/SH 협의","상가 · 업종 협의","구합니다 · 임차 희망"}){Button b=button(s,()->show(s.startsWith("상가")?"B02":s.startsWith("구합니다")?"N09":"B01",true));add(c,b);}
    }else if(title.contains("날짜")||title.contains("일정")||title.contains("달력")||title.contains("시간")||title.contains("예정일")){DatePicker date=new DatePicker(this);add(c,date);add(c,button("선택 확인 (모의)",()->Toast.makeText(this,"연구용 선택",Toast.LENGTH_SHORT).show()));
    }else if(title.contains("사진")||title.contains("동영상")||title.contains("평면도")||title.contains("지도")||title.contains("공간별")){TextView ph=text("사진·지도·도면 자리표시자",18,true);ph.setGravity(Gravity.CENTER);ph.setBackgroundColor(Color.rgb(222,232,235));c.addView(ph,new LinearLayout.LayoutParams(-1,dp(155)));add(c,button("보기 (모의)",()->Toast.makeText(this,"자리표시자",Toast.LENGTH_SHORT).show()));
    }else if(title.contains("상세")||title.contains("비교")||title.contains("내역")||title.contains("분석")||title.contains("보고서")||title.contains("상태")||title.contains("정보")){for(String label:new String[]{"기본 정보","조건 및 비용","추가 확인 사항"}){add(c,text(label,16,true));add(c,text("자체 테스트 데이터 자리",14,false));}}
    else if(title.contains("선택")||title.contains("필터")||title.contains("조건")||title.contains("설정")||title.contains("전환")){for(String label:new String[]{"가능","협의","미확인"}){CheckBox check=new CheckBox(this);check.setText(label);add(c,check);}}
    else {EditText e=new EditText(this);e.setHint(action+" (모의 입력)");add(c,e);add(c,button("확인 (모의)",()->Toast.makeText(this,"실제 저장되지 않습니다",Toast.LENGTH_SHORT).show()));}
  }
  void openCatalog(boolean push){if(push&&!current.isEmpty())history.push(current);current="@catalog";links.clear();base("전체 화면 목록");heading.setContentDescription("route:@catalog");add(body,text("기획 210개 + 정적 참조 후보 1,313개 · 중복 통합 없음",15,false));
    LinkedHashSet<String> groups=new LinkedHashSet<>();groups.add("전체");for(JSONObject p:routes.values())groups.add(p.optString("group"));
    Spinner spin=new Spinner(this);ArrayList<String> names=new ArrayList<>(groups);spin.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,names));add(body,spin);spin.setSelection(Math.max(0,names.indexOf(filter)));EditText input=new EditText(this);input.setSingleLine(true);input.setHint("ID 또는 화면 이름 검색");input.setText(query);add(body,input);
    list=col();add(body,list);spin.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onItemSelected(AdapterView<?> p,View v,int pos,long id){String val=names.get(pos);if(!val.equals(filter)){filter=val;listPage=0;populate();}}public void onNothingSelected(AdapterView<?> p){}});input.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int a,int c,int f){}public void onTextChanged(CharSequence s,int a,int b,int c){query=s.toString();listPage=0;populate();}public void afterTextChanged(Editable e){}});populate();
  }
  void populate(){if(list==null)return;ArrayList<String> matches=new ArrayList<>();for(String id:order){JSONObject p=routes.get(id);if((filter.isEmpty()||filter.equals("전체")||filter.equals(p.optString("group")))&&(id+" "+p.optString("title")).toLowerCase(Locale.ROOT).contains(query.toLowerCase(Locale.ROOT)))matches.add(id);}
    list.removeAllViews();int start=listPage*40;add(list,text("검색 결과 "+matches.size()+"개 · "+(start+1)+"~"+Math.min(start+40,matches.size()),14,true));for(int i=start;i<Math.min(start+40,matches.size());i++)link(list,matches.get(i));LinearLayout nav=row();Button left=button("이전 목록",()->{listPage--;populate();});left.setEnabled(listPage>0);Button right=button("다음 목록",()->{listPage++;populate();});right.setEnabled(start+40<matches.size());weight(nav,left);weight(nav,right);add(list,nav);
  }
  void goBack(){if(history.isEmpty()){if(!current.equals("A01"))show("A01",false);else super.onBackPressed();return;}String id=history.pop();if(id.equals("@catalog"))openCatalog(false);else show(id,false);}
  @Override public void onBackPressed(){goBack();}
}

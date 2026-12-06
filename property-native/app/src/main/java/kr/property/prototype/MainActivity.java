package kr.property.prototype;

import android.app.*;
import android.os.Bundle;
import android.content.*;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.*;
import android.widget.*;
import java.util.*;
import org.json.*;

public class MainActivity extends Activity {
    private static final int INK=Color.rgb(23,58,64), TEAL=Color.rgb(21,122,115), PALE=Color.rgb(239,246,244), GREY=Color.rgb(84,103,106);
    private LinearLayout root, body; private android.content.SharedPreferences db;
    private final ArrayList<Listing> listings=new ArrayList<>();
    private String segment="주거", condition="전체", route="home", selectedId="";
    private static class Listing {
        String id, type, title, area, price, terms;
        Listing(String i,String t,String n,String a,String p,String c){id=i;type=t;title=n;area=a;price=p;terms=c;}
        JSONObject json() throws JSONException {return new JSONObject().put("id",id).put("type",type).put("title",title).put("area",area).put("price",price).put("terms",terms);}
    }
    @Override public void onCreate(Bundle state){super.onCreate(state);db=getSharedPreferences("property_demo",MODE_PRIVATE);seed();showHome();}
    private void seed(){
        listings.add(new Listing("H1","주거","마곡나루 오피스텔","서울 강서구","보증금 1,000만원 / 월 65만원","LH·SH 가능|반려동물 협의|주차 가능"));
        listings.add(new Listing("H2","주거","등촌동 분리형 원룸","서울 강서구","전세 1억 3,000만원","LH·SH 가능|단기 불가|전입 가능"));
        listings.add(new Listing("H3","주거","합정동 작은 주택","서울 마포구","보증금 500만원 / 월 75만원","반려동물 가능|단기 가능|전입 가능"));
        listings.add(new Listing("C1","상가","마곡역 1층 소형 점포","서울 강서구","보증금 3,000만원 / 월 180만원","사업자등록 가능|시설 양도 협의|업종 협의"));
        listings.add(new Listing("C2","상가","홍대 인근 공유 사무실","서울 마포구","보증금 500만원 / 월 50만원","단기 가능|사업자등록 가능|주차 협의"));
        try{JSONArray a=new JSONArray(db.getString("registered","[]"));for(int i=0;i<a.length();i++){JSONObject j=a.getJSONObject(i);listings.add(new Listing(j.getString("id"),j.getString("type"),j.getString("title"),j.getString("area"),j.getString("price"),j.getString("terms")));}}catch(JSONException e){throw new IllegalStateException(e);}
    }
    private int dp(int n){return (int)(getResources().getDisplayMetrics().density*n+.5f);}
    private LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    private GradientDrawable bg(int color,int radius){GradientDrawable g=new GradientDrawable();g.setColor(color);g.setCornerRadius(dp(radius));return g;}
    private TextView text(String s,int size,int color,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);if(bold)t.setTypeface(null,Typeface.BOLD);t.setPadding(0,dp(5),0,dp(5));return t;}
    private void label(String s){body.addView(text(s,15,GREY,false));}
    private void heading(String s){body.addView(text(s,23,INK,true));}
    private Button btn(String s,Runnable run,boolean primary){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(primary?Color.WHITE:INK);b.setBackground(bg(primary?TEAL:PALE,10));b.setMinHeight(dp(50));b.setOnClickListener(v->run.run());LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(0,dp(5),0,dp(5));b.setLayoutParams(p);return b;}
    private void action(String s,Runnable r,boolean primary){body.addView(btn(s,r,primary));}
    private void start(String key,String title,boolean nav){route=key;root=column();root.setBackgroundColor(Color.WHITE);setContentView(root);
        LinearLayout header=column();header.setBackgroundColor(INK);header.setPadding(dp(20),dp(12),dp(20),dp(12));
        header.addView(text("부동산  /  "+title,20,Color.WHITE,true));TextView tag=text("개발 검증용 · 가상 데이터",12,Color.WHITE,false);header.addView(tag);root.addView(header);
        ScrollView scroll=new ScrollView(this);body=column();body.setPadding(dp(20),dp(12),dp(20),dp(16));scroll.addView(body);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        if(nav){LinearLayout bar=new LinearLayout(this);bar.setGravity(Gravity.CENTER);String[] names={"탐색","찜","임장","메시지","관리"};Runnable[] f={this::showHome,this::showSaved,this::showVisits,this::showMessages,this::showManage};
            for(int i=0;i<names.length;i++){final Runnable go=f[i];Button b=btn(names[i],go,false);b.setTextSize(12);bar.addView(b,new LinearLayout.LayoutParams(0,dp(54),1));}root.addView(bar);}
        android.util.Log.i("PROPERTY_NAV","ROUTE "+key);
    }
    private void chips(String[] names,java.util.function.Consumer<String> fn){LinearLayout r=new LinearLayout(this);for(String s:names){Button b=btn(s,()->fn.accept(s),s.equals(condition)||s.equals(segment));b.setTextSize(12);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(48),1);p.setMargins(dp(2),0,dp(2),0);r.addView(b,p);}body.addView(r);}
    private void showHome(){start("home","조건으로 집 찾기",true);heading("어떤 공간을 찾으시나요?");chips(new String[]{"주거","상가"},s->{segment=s;condition="전체";showHome();});
        label("조건을 먼저 선택하세요");chips(new String[]{"전체","LH·SH 가능","단기 가능"},s->{condition=s;showHome();});chips(new String[]{"반려동물 가능","사업자등록 가능","시설 양도 협의"},s->{condition=s;showHome();});action("지역·키워드 검색",this::showSearch,false);
        label("매물 모아보기 · "+segment+" / "+condition);int n=0;for(Listing l:listings)if(l.type.equals(segment)&&(condition.equals("전체")||Arrays.asList(l.terms.split("\\|")).contains(condition))){card(l);n++;}if(n==0)label("해당 조건에 맞는 매물이 없습니다.");
        action("임차인 매물 등록",this::showRegister,false);}
    private void card(Listing l){LinearLayout box=column();box.setPadding(dp(14),dp(10),dp(14),dp(10));box.setBackground(bg(PALE,12));box.addView(text(l.type+"  ·  "+l.area,13,TEAL,true));box.addView(text(l.title,19,INK,true));box.addView(text(l.price,15,INK,false));box.addView(text(l.terms.replace("|","  ·  "),13,GREY,false));box.addView(btn("상세 보기 "+l.title,()->showDetail(l),false));LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.setMargins(0,dp(7),0,dp(7));body.addView(box,lp);}
    private void showSearch(){start("search","지역·키워드 검색",true);EditText q=edit("지역 또는 매물명");action("검색",()->{String k=q.getText().toString();start("results","검색 결과",true);int n=0;for(Listing l:listings)if((l.title+" "+l.area+" "+l.terms).contains(k)){card(l);n++;}if(n==0)label("검색 결과 없음");},true);}
    private Listing find(String id){for(Listing l:listings)if(l.id.equals(id))return l;return null;}
    private Set<String> saved(){return new HashSet<>(db.getStringSet("saved",Collections.emptySet()));}
    private void showDetail(Listing l){selectedId=l.id;start("detail","임대 상세",true);heading(l.title);label(l.area+"  ·  "+l.type);heading(l.price);label("상세 조건");for(String s:l.terms.split("\\|"))label("• "+s);label("표시되지 않은 조건은 미확인입니다.");action(saved().contains(l.id)?"찜 해제":"찜 저장",()->{Set<String> s=saved();if(!s.add(l.id))s.remove(l.id);db.edit().putStringSet("saved",s).commit();showDetail(l);},false);
        action("임장 가능 날짜",()->showCalendar(l),true);action("임차인 연락하기",()->showCompose(l,"임차인"),false);action("임대인에게 문의하기",()->showCompose(l,"임대인"),false);
        if(l.type.equals("상가"))action("상권·창업 분석",()->showCommercial(l),false);action("계약 준비",()->showContract(l),false);}
    private void showCalendar(Listing l){start("calendar","임장 날짜",true);heading(l.title);label("방문 요청일 선택 (가상 일정)");DatePicker p=new DatePicker(this);p.setMinDate(System.currentTimeMillis()-86400000L);body.addView(p);action("임장 요청 저장",()->{String date=String.format(Locale.US,"%04d-%02d-%02d",p.getYear(),p.getMonth()+1,p.getDayOfMonth());append("visits",l.title+" / "+date+" / 요청 대기");showVisits();},true);}
    private void append(String key,String value){try{JSONArray a=new JSONArray(db.getString(key,"[]"));a.put(value);if(!db.edit().putString(key,a.toString()).commit())throw new IllegalStateException("storage failure");android.util.Log.i("PROPERTY_STATE","SAVED "+key);}catch(JSONException e){throw new IllegalStateException(e);}}
    private void list(String key){try{JSONArray a=new JSONArray(db.getString(key,"[]"));if(a.length()==0)label("아직 등록된 내역이 없습니다.");for(int i=0;i<a.length();i++)label("• "+a.getString(i));}catch(JSONException e){throw new IllegalStateException(e);}}
    private void showVisits(){start("visits","임장 일정",true);heading("나의 방문 요청");list("visits");}
    private void showSaved(){start("saved","찜한 매물",true);Set<String> s=saved();if(s.isEmpty())label("찜한 매물이 없습니다.");for(Listing l:listings)if(s.contains(l.id))card(l);}
    private EditText edit(String hint){EditText e=new EditText(this);e.setHint(hint);e.setTextColor(INK);e.setSingleLine(false);body.addView(e,new LinearLayout.LayoutParams(-1,-2));return e;}
    private void showCompose(Listing l,String role){start("compose","문의 작성",true);heading(l.title+" · "+role);EditText e=edit("문의 내용");action("문의 초안 저장",()->{if(e.getText().toString().trim().isEmpty()){e.setError("내용을 입력하세요");return;}append("messages",l.title+" / "+role+" / "+e.getText());showMessages();},true);label("실제 전송 없이 앱에 초안만 저장합니다.");}
    private void showMessages(){start("messages","문의함",true);heading("저장된 문의 초안");list("messages");}
    private void showManage(){start("manage","임대 관리",true);action("임차인 매물 등록",this::showRegister,true);action("입주·퇴거 점검",this::showInspection,false);action("수리·하자 요청",this::showRepair,false);action("계약·갱신·해지 준비",()->showContract(null),false);action("상가·창업 분석",()->showCommercial(null),false);heading("관리 기록");list("management");}
    private void showRegister(){start("register","임차인 매물 등록",true);Spinner sp=new Spinner(this);sp.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"주거","상가"}));body.addView(sp);EditText t=edit("매물명"),a=edit("지역"),p=edit("임대 조건 (전세/월세)"),c=edit("특수 조건 (| 로 구분)");action("등록 저장",()->{if(t.length()==0||a.length()==0||p.length()==0){t.setError("매물명·지역·임대조건 필수");return;}Listing l=new Listing("U"+System.currentTimeMillis(),sp.getSelectedItem().toString(),t.getText().toString(),a.getText().toString(),p.getText().toString(),c.getText().toString());try{JSONArray ar=new JSONArray(db.getString("registered","[]"));ar.put(l.json());db.edit().putString("registered",ar.toString()).commit();listings.add(l);segment=l.type;condition="전체";showHome();}catch(JSONException e){throw new IllegalStateException(e);}},true);}
    private void showInspection(){start("inspection","입주·퇴거 점검",true);heading("시설 상태 체크");CheckBox[] checks=new CheckBox[4];String[] names={"벽·천장","바닥","전기·조명","수도·배수"};for(int i=0;i<4;i++){checks[i]=new CheckBox(this);checks[i].setText(names[i]+" 확인");body.addView(checks[i]);}EditText e=edit("하자 및 특이사항");action("점검 기록 저장",()->{StringBuilder s=new StringBuilder("점검: ");for(int i=0;i<4;i++)s.append(names[i]).append(checks[i].isChecked()?" 확인; ":" 미확인; ");append("management",s+e.getText().toString());showManage();},true);}
    private void showRepair(){start("repair","수리·하자 요청",true);EditText e=edit("수리 내용 및 위치");action("수리 요청 초안 저장",()->{if(e.length()==0){e.setError("내용을 입력하세요");return;}append("management","수리 요청 초안: "+e.getText());showManage();},true);}
    private void showContract(Listing l){start("contract","계약 사전 준비",true);label("국토교통부 전자계약과의 실제 연동은 아직 구현하지 않았습니다.");EditText e=edit("계약 당사자 및 사전 확인 사항");action("계약 준비 저장",()->{append("management","계약 준비: "+(l==null?"":l.title+" / ")+e.getText());showManage();},true);}
    private void showCommercial(Listing l){start("commercial","상가·창업 분석",true);label("실제 상권 데이터 연동 전 가상 계산기");EditText sales=edit("예상 월 매출 (만원)"),cost=edit("월 임대료·인건비·재료비 합계 (만원)");TextView result=text("예상 영업수지: —",20,INK,true);body.addView(result);action("수지 계산",()->{try{double s=Double.parseDouble(sales.getText().toString()),c=Double.parseDouble(cost.getText().toString());if(!Double.isFinite(s)||!Double.isFinite(c)||s<0||c<0)throw new NumberFormatException();result.setText(String.format(Locale.KOREA,"예상 영업수지: %,.1f만원",s-c));}catch(NumberFormatException ex){result.setText("숫자를 입력해 주세요.");}},true);}
    @Override public void onBackPressed(){if(route.equals("home")){super.onBackPressed();return;}if(Arrays.asList("calendar","compose","contract","commercial").contains(route)&&find(selectedId)!=null){showDetail(find(selectedId));return;}showHome();}
}

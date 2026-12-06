package com.hitel.mts;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import com.hitel.mts.hub.MtsHub;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import static com.hitel.mts.hub.MtsHub.Engine.HYBRID;
import static com.hitel.mts.hub.MtsHub.Engine.NATIVE;
import static com.hitel.mts.hub.MtsHub.Engine.REACT_NATIVE;
import static com.hitel.mts.hub.MtsHub.Feature.*;

public final class MainActivity extends Activity {
    private static final int INK = Color.rgb(22, 31, 50);
    private static final int MUTED = Color.rgb(111, 121, 139);
    private static final int BLUE = Color.rgb(37, 99, 235);
    private static final int GREEN = Color.rgb(16, 145, 91);
    private static final int RED = Color.rgb(220, 65, 78);
    private static final int BG = Color.rgb(245, 247, 251);
    private static final int WHITE = Color.WHITE;

    private final List<Stock> stocks = Arrays.asList(
        new Stock("삼성전자", "005930", "₩72,400", "+1.12%", true),
        new Stock("SK하이닉스", "000660", "₩184,500", "+2.36%", true),
        new Stock("NAVER", "035420", "₩211,000", "-0.47%", false),
        new Stock("현대차", "005380", "₩248,000", "+0.81%", true),
        new Stock("카카오", "035720", "₩43,250", "-1.02%", false),
        new Stock("삼성바이오로직스", "207940", "₩812,000", "+0.62%", true)
    );
    private final Map<String, Boolean> followedStrategies = new LinkedHashMap<>();
    private MtsHub hub;
    private LinearLayout page;
    private LinearLayout tabBar;
    private TextView hubStatus;
    private int selectedTab = 0;
    private int mockOrders = 0;

    private static final class Stock {
        private final String name, code, price, change; private final boolean up;
        Stock(String name, String code, String price, String change, boolean up) { this.name=name; this.code=code; this.price=price; this.change=change; this.up=up; }
        String name(){return name;} String code(){return code;} String price(){return price;} String change(){return change;} boolean up(){return up;}
    }
    private static final class Strategy {
        private final String id, title, subtitle, returnText, risk;
        Strategy(String id,String title,String subtitle,String returnText,String risk){this.id=id;this.title=title;this.subtitle=subtitle;this.returnText=returnText;this.risk=risk;}
        String id(){return id;} String title(){return title;} String subtitle(){return subtitle;} String returnText(){return returnText;} String risk(){return risk;}
    }


    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(WHITE);
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        setupHub();
        buildShell();
        renderTab(0);
    }

    private void setupHub() {
        hub = new MtsHub();
        hub.register(new PreviewModule("toss", NATIVE, EnumSet.of(HOME, SEARCH, QUOTES, PORTFOLIO)));
        hub.register(new PreviewModule("tradingview", HYBRID, EnumSet.of(CHART, STRATEGY, IDEAS, ALERTS)));
        hub.register(new PreviewModule("tickeron", HYBRID, EnumSet.of(AGENT_CATALOG, AGENT_PERFORMANCE)));
        hub.register(new PreviewModule("zulutrade", REACT_NATIVE, EnumSet.of(COPY_CONFIGURATION)));
        hub.register(new PreviewModule("investing", NATIVE, EnumSet.of(NEWS, CALENDAR)));
        hub.register(new PreviewModule("simplywallst", HYBRID, EnumSet.of(FUNDAMENTALS)));
        hub.register(new PreviewModule("therich", REACT_NATIVE, EnumSet.of(DIVIDEND)));
    }

    private void buildShell() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(20), dp(10), dp(20), dp(8));
        TextView brand = text("MTS", 25, INK, true);
        header.addView(brand, new LinearLayout.LayoutParams(0, dp(42), 1));
        TextView preview = text("PREVIEW", 10, BLUE, true);
        preview.setGravity(Gravity.CENTER);
        preview.setPadding(dp(12), dp(7), dp(12), dp(7));
        preview.setBackground(round(Color.rgb(229, 237, 255), 30));
        header.addView(preview);
        root.addView(header);

        hubStatus = text("허브 연결 확인 중", 11, MUTED, false);
        hubStatus.setPadding(dp(20), 0, dp(20), dp(10));
        root.addView(hubStatus);

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(18), dp(6), dp(18), dp(22));
        scroll.addView(page);
        root.addView(scroll, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));

        tabBar = new LinearLayout(this);
        tabBar.setOrientation(LinearLayout.HORIZONTAL);
        tabBar.setBackgroundColor(WHITE);
        tabBar.setElevation(dp(8));
        tabBar.setPadding(dp(5), dp(8), dp(5), dp(7));
        root.addView(tabBar, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, dp(66)));
        setContentView(root);
        renderTabBar();
        hubStatus.setText("중앙 허브 7개 모듈 · 15개 기능 경로 · 샘플 데이터");
    }

    private void renderTabBar() {
        tabBar.removeAllViews();
        String[] labels = {"홈", "관심종목", "전략", "내 자산"};
        String[] icons = {"⌂", "☆", "◎", "▤"};
        for (int i = 0; i < labels.length; i++) {
            final int tab = i;
            LinearLayout item = new LinearLayout(this);
            item.setGravity(Gravity.CENTER);
            item.setOrientation(LinearLayout.VERTICAL);
            TextView icon = text(icons[i], 20, selectedTab == i ? BLUE : MUTED, true);
            TextView label = text(labels[i], 10, selectedTab == i ? BLUE : MUTED, selectedTab == i);
            item.addView(icon);
            item.addView(label);
            item.setOnClickListener(v -> renderTab(tab));
            tabBar.addView(item, new LinearLayout.LayoutParams(0, -1, 1));
        }
    }

    private void renderTab(int tab) {
        selectedTab = tab;
        renderTabBar();
        page.removeAllViews();
        MtsHub.Feature feature = switch (tab) {
            case 1 -> SEARCH;
            case 2 -> AGENT_CATALOG;
            case 3 -> PORTFOLIO;
            default -> HOME;
        };
        dispatch(feature);
        if (tab == 1) renderWatchlist();
        else if (tab == 2) renderStrategies();
        else if (tab == 3) renderPortfolio();
        else renderHome();
    }

    private void dispatch(MtsHub.Feature feature) {
        try {
            MtsHub.Request request = new MtsHub.Request(feature,
                new MtsHub.Instrument("KRX", "005930"), Collections.singletonMap("screen", feature.name()));
            hub.execute(request).whenComplete((result, error) -> runOnUiThread(() -> {
                if (error == null) hubStatus.setText("허브 정상 · " + hub.availableFeatures().size()
                    + "개 기능 경로 · " + result.moduleId() + " 모듈 · 샘플 데이터");
                else hubStatus.setText("허브 오류: " + error.getMessage());
            }));
        } catch (RuntimeException e) {
            hubStatus.setText("허브 호출 실패: " + e.getMessage());
        }
    }

    private void renderHome() {
        heading("투자 홈", "시장 흐름과 선택한 전략을 한곳에서 확인하세요.");
        LinearLayout asset = card();
        label(asset, "총 모의 자산", MUTED, 12, false);
        label(asset, "₩24,830,500", INK, 29, true);
        LinearLayout gain = new LinearLayout(this);
        gain.setGravity(Gravity.CENTER_VERTICAL);
        label(gain, "오늘의 손익  ", MUTED, 12, false);
        label(gain, "+₩184,200  (+0.75%)", GREEN, 13, true);
        asset.addView(gain);
        asset.addView(space(12));
        asset.addView(pill("모의 데이터 · 실제 계좌와 연결되지 않음", Color.rgb(235, 242, 255), BLUE));
        page.addView(asset);

        sectionTitle("시장 지표", "샘플 시세");
        LinearLayout markets = new LinearLayout(this);
        markets.setOrientation(LinearLayout.HORIZONTAL);
        markets.addView(marketCard("KOSPI", "2,745.82", "+0.62%", true),
            new LinearLayout.LayoutParams(0, -2, 1));
        markets.addView(spaceHorizontal(9));
        markets.addView(marketCard("KOSDAQ", "865.31", "-0.18%", false),
            new LinearLayout.LayoutParams(0, -2, 1));
        page.addView(markets);

        sectionTitle("관심종목", "종목을 누르면 상세와 모의 주문을 볼 수 있습니다.");
        for (int i = 0; i < 4; i++) addStockRow(stocks.get(i), page);

        sectionTitle("전략 에이전트", "선택한 전략을 모의 추종하는 화면입니다.");
        LinearLayout strategy = card();
        label(strategy, "배당 성장 + 추세 추종", INK, 16, true);
        label(strategy, "샘플 전략 · 위험도 중간 · 모의 성과 +8.4%", MUTED, 12, false);
        action(strategy, "전략 목록 보기", BLUE, () -> renderTab(2));
        page.addView(strategy);
    }

    private View marketCard(String title, String value, String change, boolean up) {
        LinearLayout c = card();
        label(c, title, MUTED, 11, true);
        label(c, value, INK, 19, true);
        label(c, change, up ? GREEN : RED, 12, true);
        return c;
    }

    private void renderWatchlist() {
        heading("관심종목", "종목명 또는 종목코드를 검색하세요.");
        EditText search = new EditText(this);
        search.setSingleLine(true);
        search.setTextSize(14);
        search.setHint("예: 삼성전자, 005930");
        search.setPadding(dp(14), dp(10), dp(14), dp(10));
        search.setBackground(round(WHITE, 14));
        page.addView(search, matchWrap());
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams lp = matchWrap();
        lp.topMargin = dp(10);
        page.addView(list, lp);
        populateStocks(list, "");
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int st, int count, int after) {}
            public void onTextChanged(CharSequence s, int st, int before, int count) {
                populateStocks(list, s.toString());
            }
            public void afterTextChanged(Editable e) {}
        });
    }

    private void populateStocks(LinearLayout list, String query) {
        list.removeAllViews();
        String q = query.toLowerCase().trim();
        int found = 0;
        for (Stock stock : stocks) {
            if (!stock.name().toLowerCase().contains(q) && !stock.code().contains(q)) continue;
            addStockRow(stock, list);
            found++;
        }
        if (found == 0) label(list, "검색 결과가 없습니다.", MUTED, 13, false);
    }

    private void renderStrategies() {
        heading("전략 에이전트", "전략을 선택하고 모의 추종을 시작해 보세요.");
        page.addView(pill("실제 AI·카피 트레이딩 연결 전 · 샘플 전략", Color.rgb(255, 245, 224), Color.rgb(160, 104, 15)));
        Strategy[] strategies = {
            new Strategy("momentum", "모멘텀 추세형", "상승 추세와 거래량 변화를 추적", "+12.8%", "높음"),
            new Strategy("dividend", "배당 성장형", "배당 지속성과 현금흐름 중심", "+7.2%", "낮음"),
            new Strategy("balanced", "균형 포트폴리오형", "업종과 자산 비중을 분산", "+8.4%", "중간")
        };
        for (Strategy s : strategies) {
            LinearLayout c = card();
            LinearLayout row = new LinearLayout(this);
            row.setGravity(Gravity.CENTER_VERTICAL);
            TextView title = text(s.title(), 16, INK, true);
            row.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
            row.addView(pill("위험 " + s.risk(), Color.rgb(241, 244, 249), MUTED));
            c.addView(row);
            label(c, s.subtitle(), MUTED, 12, false);
            LinearLayout stats = new LinearLayout(this);
            stats.setGravity(Gravity.CENTER_VERTICAL);
            label(stats, "모의 누적 성과  ", MUTED, 11, false);
            label(stats, s.returnText(), GREEN, 14, true);
            c.addView(stats);
            boolean selected = Boolean.TRUE.equals(followedStrategies.get(s.id()));
            action(c, selected ? "모의 추종 선택됨" : "이 전략 모의 선택",
                selected ? GREEN : BLUE, () -> {
                    followedStrategies.put(s.id(), !Boolean.TRUE.equals(followedStrategies.get(s.id())));
                    renderTab(2);
                    Toast.makeText(this, selected ? "모의 추종 선택을 해제했습니다." : "모의 추종 전략으로 선택했습니다.", Toast.LENGTH_SHORT).show();
                });
            page.addView(c);
        }
        LinearLayout note = card();
        label(note, "실거래 연결은 아직 구현되지 않았습니다.", INK, 14, true);
        label(note, "이 화면의 수익률과 전략 설명은 UI 확인용 예시 데이터입니다.", MUTED, 12, false);
        page.addView(note);
    }

    private void renderPortfolio() {
        heading("내 자산", "실계좌가 아닌 앱 내부 모의 포트폴리오입니다.");
        LinearLayout summary = card();
        label(summary, "모의 평가금액", MUTED, 12, false);
        label(summary, "₩24,830,500", INK, 27, true);
        label(summary, "누적 모의 손익  +₩1,240,500 (+5.26%)", GREEN, 13, true);
        page.addView(summary);
        sectionTitle("보유 종목", "샘플 보유 수량");
        addHolding("삼성전자", "005930", "12주", "₩868,800");
        addHolding("SK하이닉스", "000660", "4주", "₩738,000");
        addHolding("현대차", "005380", "2주", "₩496,000");
        sectionTitle("테스트 주문", "주문 버튼은 앱 내부 숫자만 바꾸는 모의 기능입니다.");
        action(page, "종목 선택 후 모의 주문", BLUE, () -> showStockDialog(stocks.get(0)));
        label(page, "실제 증권사 계좌, 주문 API, 결제 기능은 연결되어 있지 않습니다.", MUTED, 11, false);
        label(page, "모의 주문 실행 횟수: " + mockOrders, MUTED, 11, false);
    }

    private void addHolding(String name, String code, String qty, String value) {
        LinearLayout c = card();
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        label(left, name, INK, 14, true);
        label(left, code + " · " + qty, MUTED, 11, false);
        row.addView(left, new LinearLayout.LayoutParams(0, -2, 1));
        label(row, value, INK, 14, true);
        c.addView(row);
        page.addView(c);
    }

    private void addStockRow(Stock stock, LinearLayout parent) {
        LinearLayout c = card();
        c.setPadding(dp(14), dp(13), dp(14), dp(13));
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        label(left, stock.name(), INK, 14, true);
        label(left, stock.code(), MUTED, 11, false);
        row.addView(left, new LinearLayout.LayoutParams(0, -2, 1));
        LinearLayout right = new LinearLayout(this);
        right.setOrientation(LinearLayout.VERTICAL);
        right.setGravity(Gravity.RIGHT);
        label(right, stock.price(), INK, 14, true);
        label(right, stock.change(), stock.up() ? GREEN : RED, 12, true);
        row.addView(right);
        c.addView(row);
        c.setOnClickListener(v -> showStockDialog(stock));
        parent.addView(c);
    }

    private void showStockDialog(Stock stock) {
        AlertDialog dialog = new AlertDialog.Builder(this)
            .setTitle(stock.name() + " · " + stock.code())
            .setMessage("현재 표시 가격: " + stock.price() + "\n변동률: " + stock.change()
                + "\n\n샘플 시세입니다. 실제 주문은 전송되지 않습니다.")
            .setNegativeButton("닫기", null)
            .setNeutralButton("모의 매도", null)
            .setPositiveButton("모의 매수", null)
            .create();
        dialog.setOnShowListener(v -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(b -> {
                mockOrders++;
                dialog.dismiss();
                Toast.makeText(this, stock.name() + " 모의 매수 처리 완료", Toast.LENGTH_SHORT).show();
                if (selectedTab == 3) renderTab(3);
            });
            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(b -> {
                mockOrders++;
                dialog.dismiss();
                Toast.makeText(this, stock.name() + " 모의 매도 처리 완료", Toast.LENGTH_SHORT).show();
                if (selectedTab == 3) renderTab(3);
            });
        });
        dialog.show();
    }

    private void heading(String title, String subtitle) {
        label(page, title, INK, 25, true);
        TextView sub = text(subtitle, 12, MUTED, false);
        sub.setPadding(0, dp(5), 0, dp(16));
        page.addView(sub);
    }

    private void sectionTitle(String title, String subtitle) {
        TextView t = text(title, 17, INK, true);
        t.setPadding(0, dp(20), 0, dp(4));
        page.addView(t);
        TextView s = text(subtitle, 11, MUTED, false);
        s.setPadding(0, 0, 0, dp(9));
        page.addView(s);
    }

    private LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setPadding(dp(16), dp(15), dp(16), dp(15));
        c.setBackground(round(WHITE, 18));
        LinearLayout.LayoutParams lp = matchWrap();
        lp.bottomMargin = dp(10);
        c.setLayoutParams(lp);
        return c;
    }

    private void label(LinearLayout parent, String value, int color, int size, boolean bold) {
        TextView v = text(value, size, color, bold);
        v.setPadding(0, dp(3), 0, dp(3));
        parent.addView(v);
    }

    private TextView text(String value, int size, int color, boolean bold) {
        TextView v = new TextView(this);
        v.setText(value);
        v.setTextSize(size);
        v.setTextColor(color);
        if (bold) v.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        v.setIncludeFontPadding(true);
        return v;
    }

    private TextView pill(String value, int bg, int fg) {
        TextView v = text(value, 10, fg, true);
        v.setPadding(dp(10), dp(6), dp(10), dp(6));
        v.setBackground(round(bg, 30));
        return v;
    }

    private void action(LinearLayout parent, String title, int color, Runnable run) {
        TextView b = text(title, 13, WHITE, true);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(14), dp(11), dp(14), dp(11));
        b.setBackground(round(color, 12));
        b.setOnClickListener(v -> run.run());
        LinearLayout.LayoutParams lp = matchWrap();
        lp.topMargin = dp(10);
        parent.addView(b, lp);
    }

    private GradientDrawable round(int color, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radius));
        return d;
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
    }
    private View space(int height) {
        View v = new View(this);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, dp(height)));
        return v;
    }
    private View spaceHorizontal(int width) {
        View v = new View(this);
        v.setLayoutParams(new LinearLayout.LayoutParams(dp(width), 1));
        return v;
    }
    private int dp(int value) { return (int)(value * getResources().getDisplayMetrics().density + 0.5f); }

    @Override protected void onDestroy() {
        if (hub != null) hub.close();
        super.onDestroy();
    }

    private static final class PreviewModule implements MtsHub.Module {
        private final String id;
        private final MtsHub.Engine engine;
        private final Set<MtsHub.Feature> features;
        PreviewModule(String id, MtsHub.Engine engine, Set<MtsHub.Feature> features) {
            this.id = id; this.engine = engine; this.features = features;
        }
        public String id() { return id; }
        public MtsHub.Engine engine() { return engine; }
        public Set<MtsHub.Feature> features() { return features; }
        public void initialize() {}
        public CompletionStage<MtsHub.Result> execute(MtsHub.Request request) {
            return CompletableFuture.completedFuture(new MtsHub.Result(
                request.feature(), id, previewData(), true));
        }
        private Map<String,String> previewData() {
            Map<String,String> data = new java.util.HashMap<>();
            data.put("source", "preview"); data.put("engine", engine.name()); return data;
        }
        public void close() {}
    }
}

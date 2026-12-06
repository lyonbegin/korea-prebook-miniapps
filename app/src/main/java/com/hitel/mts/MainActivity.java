package com.hitel.mts;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.HorizontalScrollView;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import com.hitel.mts.hub.MtsHub;
import com.hitel.mts.portfolio.AndroidPortfolioStorage;
import com.hitel.mts.portfolio.PortfolioLedger;
import java.util.Locale;
import org.json.JSONObject;
import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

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
    private PortfolioLedger ledger;
    private List<SourceUiRecord> sourceUiRecords = new ArrayList<>();
    private String sourceAppFilter = "all";
    private String sourceTypeFilter = "all";
    private String sourceQuery = "";
    private int sourcePageLimit = 100;
    private LinearLayout sourceResults;
    private TextView sourceCount;
    private ZipFile sourceXmlZip;

    private static final class SourceUiRecord {
        final String id, app, type, kind, title, split, root, elements, ids, idCount, text,
            includes, custom, click, refs, resourceId, resourceName, callers, sourcePath,
            candidate, evidenceType, interpretation, parseError, sourceStatus, runtime, source;
        final String searchable;
        SourceUiRecord(JSONObject o) {
            id=o.optString("id"); app=o.optString("app"); type=o.optString("type");
            kind=o.optString("kind"); title=o.optString("title"); split=o.optString("split");
            root=o.optString("root"); elements=o.optString("elements"); ids=o.optString("ids");
            idCount=o.optString("id_count"); text=o.optString("text"); includes=o.optString("includes");
            custom=o.optString("custom"); click=o.optString("click"); refs=o.optString("refs");
            resourceId=o.optString("resource_id"); resourceName=o.optString("resource_name");
            callers=o.optString("callers"); sourcePath=o.optString("source_path");
            candidate=o.optString("candidate"); evidenceType=o.optString("evidence_type");
            interpretation=o.optString("interpretation"); parseError=o.optString("parse_error");
            sourceStatus=o.optString("source_status"); runtime=o.optString("runtime"); source=o.optString("source");
            searchable=(id+" "+app+" "+type+" "+kind+" "+title+" "+split+" "+root+" "+ids+" "+text+" "+
                includes+" "+custom+" "+click+" "+refs+" "+callers+" "+sourcePath+" "+candidate+" "+
                evidenceType+" "+interpretation+" "+sourceStatus).toLowerCase(Locale.ROOT);
        }
    }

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
        loadSourceUiCatalog();
        ledger = new PortfolioLedger(new AndroidPortfolioStorage(this));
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
        String[] labels = {"홈", "관심종목", "전략", "내 자산", "원본 UI"};
        String[] icons = {"⌂", "☆", "◎", "▤", "▦"};
        for (int i = 0; i < labels.length; i++) {
            final int tab = i;
            LinearLayout item = new LinearLayout(this);
            item.setGravity(Gravity.CENTER);
            item.setOrientation(LinearLayout.VERTICAL);
            TextView icon = text(icons[i], 20, selectedTab == i ? BLUE : MUTED, true);
            TextView label = text(labels[i], 10, selectedTab == i ? BLUE : MUTED, selectedTab == i);
            item.addView(icon);
            item.addView(label);
            item.setContentDescription("탭 " + labels[i]);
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
        if (tab != 4) dispatch(feature);
        if (tab == 1) renderWatchlist();
        else if (tab == 2) renderStrategies();
        else if (tab == 3) renderPortfolio();
        else if (tab == 4) renderSourceUiCatalog();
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


    private void loadSourceUiCatalog() {
        sourceUiRecords.clear();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                new GZIPInputStream(getAssets().open("mts-source-ui-catalog.jsonl.gz")),
                StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (!line.trim().isEmpty()) sourceUiRecords.add(new SourceUiRecord(new JSONObject(line)));
            }
            hubStatusText("원본 UI 자료 " + sourceUiRecords.size() + "건 적재 완료");
        } catch (Exception e) {
            hubStatusText("원본 UI 자료를 읽지 못했습니다: " + e.getMessage());
        }
    }

    private void hubStatusText(String value) {
        if (hubStatus != null) hubStatus.setText(value);
    }

    private void renderSourceUiCatalog() {
        heading("원본 UI 전체 통합", "7개 앱의 XML·화면/컨트롤러·내비게이션 기록을 한 앱 안에 전부 보관합니다.");
        LinearLayout summary = card();
        label(summary, sourceUiRecords.size() + "개 원본 분석 항목", INK, 21, true);
        label(summary, "XML 15,337 · 화면/컨트롤러 후보 2,195 · 내비게이션 후보 1,913", MUTED, 11, false);
        label(summary, "중복 항목 삭제 없음 · 원본 앱별 구분 유지 · moomoo/eToro 제외", BLUE, 11, true);
        label(summary, "원본 XML 파일 본문도 앱 내부 자산에 포함 · 원본 앱별 분리 · 런타임 화면은 별도 검증 대상", MUTED, 10, false);
        page.addView(summary);

        addSourceFilterRow(
            new String[]{"전체 앱","Toss","TradingView","Tickeron","ZuluTrade","Investing.com","Simply Wall St","더리치"},
            new String[]{"all","toss","tradingview","tickeron","zulutrade","investing","simplywallst","therich"}, true);
        addSourceFilterRow(
            new String[]{"전체 기록","XML 전체","Layout XML","화면·컨트롤러","내비게이션"},
            new String[]{"all","XML","layout","화면·컨트롤러 후보","내비게이션 후보"}, false);

        EditText search = new EditText(this);
        search.setSingleLine(true);
        search.setTextSize(13);
        search.setHint("XML 경로, 클래스, 리소스 ID, 화면 문자열 검색");
        search.setPadding(dp(13), dp(9), dp(13), dp(9));
        search.setBackground(round(WHITE, 13));
        search.setText(sourceQuery);
        page.addView(search, matchWrap());

        sourceCount = text("검색 결과 계산 중", 11, MUTED, false);
        sourceCount.setPadding(0, dp(10), 0, dp(6));
        page.addView(sourceCount);
        sourceResults = new LinearLayout(this);
        sourceResults.setOrientation(LinearLayout.VERTICAL);
        page.addView(sourceResults, matchWrap());
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            public void onTextChanged(CharSequence s, int start, int before, int count) {
                sourceQuery = s.toString();
                sourcePageLimit = 100;
                renderSourceUiResults();
            }
            public void afterTextChanged(Editable e) {}
        });
        renderSourceUiResults();
    }

    private void addSourceFilterRow(String[] labels, String[] values, boolean appFilter) {
        HorizontalScrollView scroll = new HorizontalScrollView(this);
        scroll.setHorizontalScrollBarEnabled(false);
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(5), 0, dp(5));
        String active = appFilter ? sourceAppFilter : sourceTypeFilter;
        for (int i=0;i<labels.length;i++) {
            final String value = values[i];
            TextView chip = text(labels[i], 11, active.equals(value) ? WHITE : INK, true);
            chip.setGravity(Gravity.CENTER);
            chip.setPadding(dp(12), dp(8), dp(12), dp(8));
            chip.setBackground(round(active.equals(value) ? BLUE : WHITE, 22));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
            lp.rightMargin = dp(6);
            row.addView(chip, lp);
            chip.setOnClickListener(v -> {
                if (appFilter) sourceAppFilter = value; else sourceTypeFilter = value;
                sourcePageLimit = 100;
                renderSourceUiCatalog();
            });
        }
        scroll.addView(row);
        page.addView(scroll, matchWrap());
    }

    private boolean matchesSourceRecord(SourceUiRecord r) {
        if (!"all".equals(sourceAppFilter) && !sourceAppFilter.equals(r.app)) return false;
        if ("XML".equals(sourceTypeFilter) && !"XML".equals(r.type)) return false;
        if ("layout".equals(sourceTypeFilter) && !("XML".equals(r.type) && "layout".equals(r.kind))) return false;
        if ("화면·컨트롤러 후보".equals(sourceTypeFilter) && !"화면·컨트롤러 후보".equals(r.type)) return false;
        if ("내비게이션 후보".equals(sourceTypeFilter) && !"내비게이션 후보".equals(r.type)) return false;
        String q = sourceQuery.trim().toLowerCase(Locale.ROOT);
        return q.isEmpty() || r.searchable.contains(q);
    }

    private void renderSourceUiResults() {
        if (sourceResults == null || sourceCount == null) return;
        sourceResults.removeAllViews();
        List<SourceUiRecord> matches = new ArrayList<>();
        for (SourceUiRecord r : sourceUiRecords) if (matchesSourceRecord(r)) matches.add(r);
        sourceCount.setText(matches.size() + "개 항목 · " + Math.min(sourcePageLimit, matches.size()) + "개 표시");
        int limit = Math.min(sourcePageLimit, matches.size());
        for (int i=0;i<limit;i++) {
            SourceUiRecord r = matches.get(i);
            LinearLayout c = card();
            label(c, sourceAppLabel(r.app) + " · " + r.type + " · " + r.kind, BLUE, 10, true);
            label(c, r.title.isEmpty() ? "(원본 값 없음)" : r.title, INK, 13, true);
            if ("XML".equals(r.type)) {
                label(c, "Root: " + (r.root.isEmpty() ? "구조 미확인" : r.root) +
                    " · 요소 " + (r.elements.isEmpty() ? "?" : r.elements) +
                    " · ID " + (r.idCount.isEmpty() ? "?" : r.idCount), MUTED, 10, false);
            } else {
                label(c, r.interpretation.isEmpty() ? r.sourcePath : r.interpretation, MUTED, 10, false);
            }
            label(c, r.sourceStatus + " · " + r.id, MUTED, 9, false);
            c.setOnClickListener(v -> showSourceUiDetail(r));
            if ("layout".equals(r.kind) || ("asset-xml".equals(r.kind) && r.root.endsWith("Layout"))) {
                action(c, "화면 미리보기", BLUE, () -> showLayoutPreview(r));
            }
            sourceResults.addView(c);
        }
        if (matches.size() > limit) {
            action(sourceResults, "다음 100개 더 보기", BLUE, () -> {
                sourcePageLimit += 100;
                renderSourceUiResults();
            });
        }
        if (matches.isEmpty()) label(sourceResults, "검색 결과가 없습니다.", MUTED, 13, false);
    }

    private String sourceAppLabel(String app) {
        switch (app) {
            case "toss": return "Toss";
            case "tradingview": return "TradingView";
            case "tickeron": return "Tickeron";
            case "zulutrade": return "ZuluTrade";
            case "investing": return "Investing.com";
            case "simplywallst": return "Simply Wall St";
            case "therich": return "더리치";
            default: return app;
        }
    }

    private void showSourceUiDetail(SourceUiRecord r) {
        ScrollView scroll = new ScrollView(this);
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(16), dp(8), dp(16), dp(16));
        scroll.addView(body);
        addDetail(body, "원본 앱", sourceAppLabel(r.app));
        addDetail(body, "분류", r.type + " / " + r.kind);
        addDetail(body, "원본 경로 또는 클래스", r.title);
        addDetail(body, "Split", r.split);
        addDetail(body, "Root 태그", r.root);
        addDetail(body, "요소 수 / ID 수", r.elements + " / " + r.idCount);
        addDetail(body, "리소스 ID", r.resourceId);
        addDetail(body, "리소스 이름", r.resourceName);
        addDetail(body, "ID 참조", r.ids);
        addDetail(body, "문자열 참조", r.text);
        addDetail(body, "Include 참조", r.includes);
        addDetail(body, "커스텀 View", r.custom);
        addDetail(body, "onClick 핸들러", r.click);
        addDetail(body, "기타 리소스 참조", r.refs);
        addDetail(body, "DEX 호출 후보", r.callers);
        addDetail(body, "내비게이션 경로", r.sourcePath);
        addDetail(body, "후보 값", r.candidate);
        addDetail(body, "증거 유형", r.evidenceType);
        addDetail(body, "해석", r.interpretation);
        addDetail(body, "파싱 오류", r.parseError);
        addDetail(body, "정적 확인 상태", r.sourceStatus);
        addDetail(body, "런타임 확인 상태", r.runtime);
        addDetail(body, "원본 파일", r.source);
        if ("XML".equals(r.type)) {
            addDetail(body, "원본 XML 본문", readOriginalXml(r));
            addDetail(body, "실제 화면 렌더링 상태",
                "이 내용은 원본 APK에서 디코드한 XML 소스입니다. 원본 앱의 리소스 ID·커스텀 View·DEX 이벤트를 새 앱에서 그대로 실행하도록 재연결한 상태는 아닙니다.");
        }
        AlertDialog dialog = new AlertDialog.Builder(this)
            .setTitle(r.id)
            .setView(scroll)
            .setPositiveButton("닫기", null)
            .create();
        dialog.show();
        if (dialog.getWindow() != null) dialog.getWindow().setLayout(
            Math.min(getResources().getDisplayMetrics().widthPixels - dp(32), dp(520)),
            Math.min(getResources().getDisplayMetrics().heightPixels - dp(100), dp(620)));
    }

    private void showLayoutPreview(SourceUiRecord r) {
        String source = readOriginalXml(r);
        SourceLayoutPreview renderer = new SourceLayoutPreview(this, path -> readOriginalXmlPath(r.app, r.split, path));
        SourceLayoutPreview.Result result = renderer.render(source);
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(12), dp(12), dp(12), dp(12));
        label(body, "원본 구조 기반 미리보기 (읽기 전용)", BLUE, 14, true);
        label(body, "노드 " + result.nodes + " · 누락 속성 " + result.unknownAttributes +
            " · 대체 요소 " + result.substitutes + " · 미해결 참조 " + result.unresolved, MUTED, 11, false);
        label(body, "원본 앱의 실제 실행 화면과 동일하지 않습니다. 미확인 속성·커스텀 뷰·이미지는 대체하거나 생략합니다.", MUTED, 11, false);
        if (result.view != null) {
            LinearLayout frame = new LinearLayout(this);
            frame.setOrientation(LinearLayout.VERTICAL);
            frame.setBackgroundColor(WHITE);
            frame.addView(result.view, matchWrap());
            body.addView(frame, matchWrap());
        } else label(body, "렌더링 실패: " + result.error, RED, 12, true);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(body);
        new AlertDialog.Builder(this).setTitle(r.id + " · " + sourceAppLabel(r.app))
            .setView(scroll).setPositiveButton("닫기", null)
            .setNeutralButton("XML 원문", (d,w) -> showSourceUiDetail(r)).show();
    }

    private String readOriginalXml(SourceUiRecord r) {
        return readOriginalXmlPath(r.app, r.split, r.title);
    }

    private String readOriginalXmlPath(String app, String split, String path) {
        try {
            if (sourceXmlZip == null) {
                File cached = new File(getCacheDir(), "mts-original-xml-source.zip");
                if (!cached.exists() || cached.length() == 0) {
                    try (InputStream in = getAssets().open("mts-original-xml-source.zip");
                         FileOutputStream out = new FileOutputStream(cached)) {
                        byte[] buffer = new byte[65536];
                        int n;
                        while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
                    }
                }
                sourceXmlZip = new ZipFile(cached);
            }
            String entryName = app + "/" + split + "/" + path;
            ZipEntry entry = sourceXmlZip.getEntry(entryName);
            if (entry == null) return "원본 XML 본문을 찾지 못했습니다: " + entryName;
            try (InputStream in = sourceXmlZip.getInputStream(entry);
                 ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[16384];
                int n;
                while ((n = in.read(buffer)) != -1) out.write(buffer, 0, n);
                return new String(out.toByteArray(), StandardCharsets.UTF_8);
            }
        } catch (Exception e) {
            return "원본 XML 읽기 실패: " + e.getClass().getSimpleName() + " · " + e.getMessage();
        }
    }

    private void addDetail(LinearLayout parent, String title, String value) {
        if (value == null || value.trim().isEmpty()) return;
        label(parent, title, BLUE, 10, true);
        TextView content = text(value, 12, INK, false);
        content.setTextIsSelectable(true);
        content.setPadding(0, dp(2), 0, dp(9));
        parent.addView(content);
    }

    private void renderHome() {
        heading("투자 홈", "시장 흐름과 선택한 전략을 한곳에서 확인하세요.");
        LinearLayout asset = card();
        label(asset, "총 모의 자산", MUTED, 12, false);
        PortfolioLedger.Snapshot snapshot = ledger.snapshot();
        long marketValue = marketValue(snapshot);
        long unrealized = marketValue - costBasis(snapshot);
        label(asset, formatWon(snapshot.cash() + marketValue), INK, 29, true);
        LinearLayout gain = new LinearLayout(this);
        gain.setGravity(Gravity.CENTER_VERTICAL);
        label(gain, "보유 평가손익  ", MUTED, 12, false);
        label(gain, formatWonSigned(unrealized), unrealized >= 0 ? GREEN : RED, 13, true);
        label(asset, "주식 평가액 " + formatWon(marketValue) + " · 현금 " + formatWon(snapshot.cash()), MUTED, 11, false);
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
        int shown = 0;
        PortfolioLedger.Snapshot homeSnapshot = ledger.snapshot();
        for (Stock stock : stocks) {
            if (homeSnapshot.watchlist().contains(stock.code())) {
                addStockRow(stock, page);
                if (++shown == 4) break;
            }
        }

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
        Set<String> watched = ledger.snapshot().watchlist();
        int found = 0;
        for (Stock stock : stocks) {
            boolean matches = stock.name().toLowerCase().contains(q) || stock.code().contains(q);
            if (!matches || (q.isEmpty() && !watched.contains(stock.code()))) continue;
            addStockRow(stock, list);
            found++;
        }
        if (found == 0) label(list, q.isEmpty()
            ? "관심종목이 없습니다. 종목을 검색해서 ☆를 눌러 추가하세요."
            : "검색 결과가 없습니다.", MUTED, 13, false);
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
        PortfolioLedger.Snapshot snapshot = ledger.snapshot();
        long marketValue = marketValue(snapshot);
        long cost = costBasis(snapshot);
        long pnl = marketValue - cost;
        heading("내 자산", "앱 내부에 저장되는 모의 포트폴리오입니다.");
        LinearLayout summary = card();
        label(summary, "모의 총자산", MUTED, 12, false);
        label(summary, formatWon(snapshot.cash() + marketValue), INK, 27, true);
        label(summary, "주식 평가액 " + formatWon(marketValue), MUTED, 12, false);
        label(summary, "주문 가능 현금 " + formatWon(snapshot.cash()), MUTED, 12, false);
        label(summary, "평가손익 " + formatWonSigned(pnl), pnl >= 0 ? GREEN : RED, 13, true);
        page.addView(summary);

        sectionTitle("보유 종목", snapshot.positions().size() + "개 종목 · 현재 모의 시세 기준");
        if (snapshot.positions().isEmpty()) label(page, "보유 종목이 없습니다.", MUTED, 13, false);
        for (PortfolioLedger.Position position : snapshot.positions().values()) addHolding(position);

        sectionTitle("모의 주문", "매수·매도 결과가 이 기기 안의 모의 원장에 저장됩니다.");
        action(page, "삼성전자 모의 주문", BLUE, () -> showStockDialog(stocks.get(0)));
        sectionTitle("최근 주문 내역", "실제 증권사로 전송되지 않은 모의 체결");
        int count = 0;
        for (PortfolioLedger.Order order : snapshot.orders()) {
            if (count++ == 10) break;
            LinearLayout c = card();
            LinearLayout row = new LinearLayout(this);
            row.setGravity(Gravity.CENTER_VERTICAL);
            LinearLayout left = new LinearLayout(this);
            left.setOrientation(LinearLayout.VERTICAL);
            label(left, order.name() + " · " + (order.side() == PortfolioLedger.Side.BUY ? "매수" : "매도"), INK, 13, true);
            label(left, order.id() + " · " + order.quantity() + "주 × " + formatWon(order.price()), MUTED, 11, false);
            row.addView(left, new LinearLayout.LayoutParams(0, -2, 1));
            label(row, formatWon(order.total()), INK, 13, true);
            c.addView(row);
            page.addView(c);
        }
        if (snapshot.orders().isEmpty()) label(page, "아직 모의 주문 내역이 없습니다.", MUTED, 12, false);
        label(page, "실제 증권사 계좌·주문 API·결제 기능은 연결되어 있지 않습니다.", MUTED, 11, false);
    }

    private void addHolding(PortfolioLedger.Position position) {
        long price = marketPrice(position.symbol(), position.averagePrice());
        long value = Math.multiplyExact(position.quantity(), price);
        long pnl = value - position.costBasis();
        LinearLayout c = card();
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout left = new LinearLayout(this);
        left.setOrientation(LinearLayout.VERTICAL);
        label(left, position.name(), INK, 14, true);
        label(left, position.symbol() + " · " + position.quantity() + "주 · 평단 " + formatWon(position.averagePrice()), MUTED, 11, false);
        row.addView(left, new LinearLayout.LayoutParams(0, -2, 1));
        LinearLayout right = new LinearLayout(this);
        right.setOrientation(LinearLayout.VERTICAL);
        right.setGravity(Gravity.RIGHT);
        label(right, formatWon(value), INK, 14, true);
        label(right, formatWonSigned(pnl), pnl >= 0 ? GREEN : RED, 11, true);
        row.addView(right);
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
        boolean isWatched = ledger.snapshot().watchlist().contains(stock.code());
        TextView favorite = text(isWatched ? "★" : "☆", 22, isWatched ? BLUE : MUTED, true);
        favorite.setGravity(Gravity.CENTER);
        favorite.setPadding(dp(12), 0, 0, 0);
        favorite.setContentDescription("관심종목 " + stock.name() + " " + stock.code());
        favorite.setOnClickListener(v -> {
            boolean added = ledger.toggleWatchlist(stock.code());
            Toast.makeText(this, added ? "관심종목에 추가했습니다." : "관심종목에서 삭제했습니다.", Toast.LENGTH_SHORT).show();
            renderTab(selectedTab);
        });
        row.addView(favorite);
        c.addView(row);
        c.setOnClickListener(v -> showStockDialog(stock));
        parent.addView(c);
    }

    private void showStockDialog(Stock stock) {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(22), dp(8), dp(22), dp(8));
        label(form, "현재 모의 표시 가격  " + stock.price(), INK, 14, true);
        label(form, "수량을 입력하면 예수금·보유 수량을 검증한 뒤 앱 내부 원장에 반영합니다.", MUTED, 11, false);
        EditText quantity = new EditText(this);
        quantity.setSingleLine(true);
        quantity.setInputType(InputType.TYPE_CLASS_NUMBER);
        quantity.setHint("주문 수량");
        quantity.setText("1");
        form.addView(quantity, matchWrap());

        AlertDialog dialog = new AlertDialog.Builder(this)
            .setTitle(stock.name() + " · " + stock.code())
            .setView(form)
            .setNegativeButton("닫기", null)
            .setNeutralButton("모의 매도", null)
            .setPositiveButton("모의 매수", null)
            .create();
        dialog.setOnShowListener(v -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(b ->
                submitSimulatedOrder(dialog, quantity, stock, PortfolioLedger.Side.BUY));
            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(b ->
                submitSimulatedOrder(dialog, quantity, stock, PortfolioLedger.Side.SELL));
        });
        dialog.show();
    }

    private void submitSimulatedOrder(AlertDialog dialog, EditText quantity, Stock stock,
                                      PortfolioLedger.Side side) {
        try {
            String raw = quantity.getText().toString().trim();
            if (raw.isEmpty()) throw new IllegalArgumentException("주문 수량을 입력해 주세요.");
            long amount = Long.parseLong(raw);
            PortfolioLedger.Order order = ledger.placeOrder(side, stock.code(), stock.name(),
                amount, parseWon(stock.price()));
            dialog.dismiss();
            String label = side == PortfolioLedger.Side.BUY ? "매수" : "매도";
            Toast.makeText(this, order.id() + " " + stock.name() + " 모의 " + label + " 체결", Toast.LENGTH_SHORT).show();
            renderTab(selectedTab);
        } catch (RuntimeException e) {
            Toast.makeText(this, e.getMessage() == null ? "주문을 처리하지 못했습니다." : e.getMessage(),
                Toast.LENGTH_LONG).show();
        }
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
    private long marketPrice(String symbol, long fallback) {
        for (Stock stock : stocks) if (stock.code().equals(symbol)) return parseWon(stock.price());
        return fallback;
    }

    private long marketValue(PortfolioLedger.Snapshot snapshot) {
        long total = 0;
        for (PortfolioLedger.Position position : snapshot.positions().values()) {
            total = Math.addExact(total, Math.multiplyExact(position.quantity(),
                marketPrice(position.symbol(), position.averagePrice())));
        }
        return total;
    }

    private long costBasis(PortfolioLedger.Snapshot snapshot) {
        long total = 0;
        for (PortfolioLedger.Position position : snapshot.positions().values())
            total = Math.addExact(total, position.costBasis());
        return total;
    }

    private long parseWon(String value) {
        String digits = value.replaceAll("[^0-9]", "");
        if (digits.isEmpty()) throw new IllegalArgumentException("가격을 확인할 수 없습니다.");
        return Long.parseLong(digits);
    }

    private String formatWon(long value) { return String.format(Locale.KOREA, "₩%,d", value); }
    private String formatWonSigned(long value) {
        return (value > 0 ? "+" : "") + formatWon(value);
    }

    private int dp(int value) { return (int)(value * getResources().getDisplayMetrics().density + 0.5f); }

    @Override protected void onDestroy() {
        if (sourceXmlZip != null) {
            try { sourceXmlZip.close(); } catch (Exception ignored) {}
            sourceXmlZip = null;
        }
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

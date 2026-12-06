package com.hitel.mts;

import android.content.Context;

import androidx.test.core.app.ActivityScenario;
import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.action.ViewActions.click;
import static androidx.test.espresso.action.ViewActions.replaceText;
import static androidx.test.espresso.matcher.ViewMatchers.withContentDescription;
import static androidx.test.espresso.matcher.ViewMatchers.withHint;
import static androidx.test.espresso.matcher.ViewMatchers.withText;
import static androidx.test.espresso.assertion.ViewAssertions.matches;
import static androidx.test.espresso.matcher.ViewMatchers.isDisplayed;
import static org.hamcrest.Matchers.containsString;

@RunWith(AndroidJUnit4.class)
public final class MainActivityTest {
    @Before public void clearLocalDemoLedger() {
        Context context = ApplicationProvider.getApplicationContext();
        context.getSharedPreferences("mts_simulated_portfolio", Context.MODE_PRIVATE)
            .edit().clear().commit();
    }

    @Test public void homeShowsSeededLocalPortfolio() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            onView(withText("투자 홈")).check(matches(isDisplayed()));
            onView(withText("₩24,830,500")).check(matches(isDisplayed()));
            onView(withText("모의 데이터 · 실제 계좌와 연결되지 않음")).check(matches(isDisplayed()));
        }
    }

    @Test public void searchCanAddAndPersistWatchlistItem() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            onView(withContentDescription("탭 관심종목")).perform(click());
            onView(withHint("예: 삼성전자, 005930")).perform(replaceText("NAVER"));
            onView(withContentDescription("관심종목 NAVER 035420")).perform(click());
            onView(withText("NAVER")).check(matches(isDisplayed()));
            scenario.recreate();
            onView(withContentDescription("탭 관심종목")).perform(click());
            onView(withText("NAVER")).check(matches(isDisplayed()));
        }
    }

    @Test public void simulatedBuyUpdatesHoldingsCashAndSurvivesActivityRecreation() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            onView(withText("삼성전자")).perform(click());
            onView(withHint("주문 수량")).perform(replaceText("2"));
            onView(withText("모의 매수")).perform(click());
            onView(withContentDescription("탭 내 자산")).perform(click());
            onView(withText(containsString("14주 · 평단 ₩70,342"))).check(matches(isDisplayed()));
            onView(withText("SIM-1 · 2주 × ₩72,400")).check(matches(isDisplayed()));
            scenario.recreate();
            onView(withContentDescription("탭 내 자산")).perform(click());
            onView(withText(containsString("14주 · 평단 ₩70,342"))).check(matches(isDisplayed()));
            onView(withText("SIM-1 · 2주 × ₩72,400")).check(matches(isDisplayed()));
        }
    }


    @Test public void oneAppContainsAllSevenOriginalUiInventoriesWithoutDeduplication() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            onView(withContentDescription("탭 원본 UI")).perform(click());
            onView(withText(containsString("19,445개 원본 분석 항목"))).check(matches(isDisplayed()));
            onView(withText("Layout XML")).perform(click());
            onView(withText(containsString("6,766개 항목"))).check(matches(isDisplayed()));
            onView(withText("전체 기록")).perform(click());
            onView(withText("TradingView")).perform(click());
            onView(withText(containsString("4,150개 항목"))).check(matches(isDisplayed()));
        }
    }

    @Test public void originalXmlDetailShowsSourceAndRuntimeEvidenceBoundary() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            onView(withContentDescription("탭 원본 UI")).perform(click());
            onView(withText("assets/mbridge_download_dialog_view.xml")).perform(click());
            onView(withText("실제 화면 렌더링 상태")).check(matches(isDisplayed()));
            onView(withText(containsString("XML 본문이 아닌 경로와 구조 인덱스"))).check(matches(isDisplayed()));
        }
    }

    @Test public void simulatedSellReducesPositionAndRecordsOrder() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            onView(withText("삼성전자")).perform(click());
            onView(withHint("주문 수량")).perform(replaceText("2"));
            onView(withText("모의 매도")).perform(click());
            onView(withContentDescription("탭 내 자산")).perform(click());
            onView(withText(containsString("10주 · 평단 ₩70,000"))).check(matches(isDisplayed()));
            onView(withText("SIM-1 · 2주 × ₩72,400")).check(matches(isDisplayed()));
        }
    }
}

package com.hitel.life;

import static androidx.test.espresso.Espresso.onView;
import static androidx.test.espresso.matcher.ViewMatchers.withId;
import static androidx.test.espresso.matcher.ViewMatchers.withClassName;
import static org.hamcrest.Matchers.is;
import static org.junit.Assert.*;

import android.content.Intent;
import android.view.View;
import android.webkit.WebView;

import androidx.test.espresso.UiController;
import androidx.test.espresso.ViewAction;
import androidx.test.rule.ActivityTestRule;
import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.hamcrest.Matcher;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

@RunWith(AndroidJUnit4.class)
public final class MainActivityInstrumentedTest {
    @Rule
    public final ActivityTestRule<MainActivity> activityRule =
            new ActivityTestRule<>(MainActivity.class);

    private String eval(String script) throws Exception {
        AtomicReference<String> result = new AtomicReference<>();
        CountDownLatch done = new CountDownLatch(1);
        onView(withId(R.id.hitel_webview)).perform(new ViewAction() {
            @Override public Matcher<View> getConstraints() {
                return withClassName(is(WebView.class.getName()));
            }
            @Override public String getDescription() {
                return "evaluate JavaScript in the running HITEL WebView";
            }
            @Override public void perform(UiController controller, View view) {
                ((WebView) view).evaluateJavascript(script, value -> {
                    result.set(value);
                    done.countDown();
                });
            }
        });
        assertTrue("WebView JavaScript callback timed out", done.await(15, TimeUnit.SECONDS));
        return result.get();
    }

    private void awaitJs(String expression) throws Exception {
        long deadline = System.currentTimeMillis() + 20000;
        String last = null;
        while (System.currentTimeMillis() < deadline) {
            last = eval("Boolean(" + expression + ")");
            if ("true".equals(last)) return;
            Thread.sleep(200);
        }
        fail("Timed out waiting for JS condition: " + expression + "; last=" + last);
    }

    private JSONObject makeTestPayload() throws Exception {
        String[] keys = {"activities","attractions","beauty","cafe","entertainment",
                "events","food","health","life","lodging","nature","others",
                "shopping","space_rental","train_ticket"};
        String[] labels = {"레저/체험","여행/명소","뷰티","카페","스포츠/오락",
                "공연/전시","음식점","건강/의료","생활/편의","숙박","자연",
                "기타","쇼핑/유통","장소대여","승차권"};
        JSONArray categories = new JSONArray();
        JSONArray places = new JSONArray();
        JSONArray details = new JSONArray();
        JSONArray products = new JSONArray();
        JSONArray schedules = new JSONArray();
        JSONArray reviewStats = new JSONArray();
        JSONArray links = new JSONArray();
        for (int i = 0; i < keys.length; i++) {
            String key = keys[i];
            String id = "TEST_ONLY_PLACE_" + key;
            String bookingId = "TEST_ONLY_BOOKING_" + key;
            String productId = "TEST_ONLY_PRODUCT_" + key;
            categories.put(new JSONObject()
                    .put("id", "TEST_ONLY_CATEGORY_" + key)
                    .put("label", labels[i])
                    .put("industryKey", key));
            places.put(new JSONObject()
                    .put("id", id)
                    .put("name", "TEST_ONLY_" + key)
                    .put("category", labels[i])
                    .put("categoryId", "TEST_ONLY_CATEGORY_" + key)
                    .put("industryKey", key)
                    .put("address", "서울 강서구 테스트로 1")
                    .put("hasBooking", true)
                    .put("bookingBusinessId", bookingId)
                    .put("representativePrice", 15000)
                    .put("publicPhone", "02-000-0000"));
            details.put(new JSONObject()
                    .put("placeId", id)
                    .put("name", "TEST_ONLY_" + key)
                    .put("address", "서울 강서구 테스트로 1")
                    .put("publicPhone", "02-000-0000")
                    .put("businessHours", "10:00~20:00"));
            products.put(new JSONObject()
                    .put("id", productId)
                    .put("placeId", id)
                    .put("bookingBusinessId", bookingId)
                    .put("kind", "TEST_ONLY")
                    .put("name", "TEST_ONLY_ITEM_" + key)
                    .put("price", new JSONObject().put("amount", 15000).put("currency", "KRW")));
            schedules.put(new JSONObject()
                    .put("id", "TEST_ONLY_SCHEDULE_" + key)
                    .put("productId", productId)
                    .put("bookingBusinessId", bookingId)
                    .put("date", "2026-12-12")
                    .put("startAt", "2026-12-12 10:00")
                    .put("available", false)
                    .put("observedAt", "2026-12-06T00:00:00+09:00"));
            reviewStats.put(new JSONObject()
                    .put("placeId", id).put("count", 8).put("rating", 4.7));
            links.put(new JSONObject()
                    .put("placeId", id).put("kind", "booking")
                    .put("verifiedPublicUrl", "https://example.invalid/booking"));
        }
        JSONObject records = new JSONObject()
                .put("categories", categories)
                .put("places", places)
                .put("details", details)
                .put("products", products)
                .put("schedules", schedules)
                .put("reviewStats", reviewStats)
                .put("links", links);
        return new JSONObject()
                .put("schemaVersion", "0.1")
                .put("mode", "authorized_input")
                .put("source", "SYNTHETIC_TEST_ONLY_ANDROID_EMULATOR")
                .put("exportedAt", "2026-12-06T00:00:00+09:00")
                .put("records", records)
                .put("coverage", new JSONObject().put("testOnly", true));
    }

    private void importTestPayload() throws Exception {
        String payload = makeTestPayload().toString();
        String quoted = JSONObject.quote(payload);
        String script = "(function(){"
                + "const input=document.getElementById('file');"
                + "const file=new File([" + quoted + "],'hitel-emulator-test.json',{type:'application/json'});"
                + "Object.defineProperty(input,'files',{configurable:true,value:[file]});"
                + "input.dispatchEvent(new Event('change',{bubbles:true}));"
                + "return true;"
                + "})()";
        assertEquals("true", eval(script));
        awaitJs("document.getElementById('source').textContent.includes('가져온 업체 15개')");
    }

    @Test
    public void localWebViewHomeAndNativeBridgeLoad() throws Exception {
        awaitJs("document.querySelector('.welcome-card') && document.querySelector('.quick-grid .app-shortcut')");
        assertEquals("8", eval("String(document.querySelectorAll('.quick-grid .app-shortcut').length)"));
        assertEquals("true", eval("String(!!window.HitelBridge && !!window.HitelBridge.appVersion())"));
        assertEquals("true", eval("String(document.querySelectorAll('.category-grid button').length === 16)"));
    }

    @Test
    public void allFifteenIndustriesAndNinetyFormVariantsRender() throws Exception {
        importTestPayload();
        String result = eval("(function(){try{"
                + "let tested=0; const types=['STANDARD','DELIVERY','PICKUP','VISIT','DRIVETHRU','DELIVERY_ROBOT'];"
                + "for(let i=0;i<15;i++){"
                + "let cats=[...document.querySelectorAll('.category-grid button')];"
                + "if(!cats[i])return 'FAIL:no-category-'+i; cats[i].click();"
                + "let place=document.querySelector('#screen .place'); if(!place)return 'FAIL:no-place-'+i; place.click();"
                + "let request=[...document.querySelectorAll('#screen button')].find(x=>x.textContent.includes('이용 요청 작성'));"
                + "if(!request)return 'FAIL:no-request-'+i; request.click();"
                + "let select=document.querySelector('#screen select'); if(!select)return 'FAIL:no-type-select-'+i;"
                + "for(const type of types){select.value=type;select.dispatchEvent(new Event('change',{bubbles:true}));"
                + "if(!document.querySelector('#screen .draft'))return 'FAIL:no-form-'+i+'-'+type;const form=document.querySelector('#screen .draft');if(form.querySelectorAll('input').length===0){if(!form.textContent.includes('공급자 요청 항목')||form.querySelector('button[type=submit]'))return 'FAIL:empty-form-guard-'+i+'-'+type;}else if(!form.querySelector('button[type=submit]'))return 'FAIL:no-submit-'+i+'-'+type;"
                + "tested++;}"
                + "let back=[...document.querySelectorAll('#screen button')].find(x=>x.textContent.includes('‹ 상세'));"
                + "if(!back)return 'FAIL:no-back-detail-'+i;back.click();"
                + "back=[...document.querySelectorAll('#screen button')].find(x=>x.textContent.includes('‹ 목록'));"
                + "if(!back)return 'FAIL:no-back-list-'+i;back.click();"
                + "let home=[...document.querySelectorAll('#screen button')].find(x=>x.textContent==='홈');"
                + "if(!home)return 'FAIL:no-home-'+i;home.click();"
                + "}return 'PASS:'+tested;"
                + "}catch(e){return 'ERROR:'+e.message;}})()");
        assertEquals("90", eval("String(" + result + ".startsWith('PASS:') ? " + result + ".split(':')[1] : 0)"));
    }

    @Test
    public void importSearchDetailProductScheduleAndRequestDraftWork() throws Exception {
        importTestPayload();
        eval("location.reload(); true");
        awaitJs("document.getElementById('source').textContent.includes('가져온 업체 15개')");
        eval("document.querySelectorAll('#nav button')[1].click()");
        awaitJs("document.querySelectorAll('#screen .place').length===15");
        eval("document.querySelectorAll('#nav button')[0].click()");
        eval("document.querySelectorAll('.category-grid button')[2].click()");
        awaitJs("document.querySelector('#screen h1') && document.querySelector('#screen h1').textContent.includes('뷰티')");
        eval("document.getElementById('query').value='TEST_ONLY_beauty';"
                + "document.getElementById('search-form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));");
        awaitJs("document.querySelectorAll('#screen .place').length===1");
        eval("document.querySelector('#screen .place').click()");
        awaitJs("document.querySelector('#screen').textContent.includes('TEST_ONLY_ITEM_beauty')");
        assertEquals("true", eval("String(document.querySelector('#screen').textContent.includes('15,000'))"));
        assertEquals("true", eval("String(document.querySelector('#screen').textContent.includes('관측 당시 불가'))"));
        assertEquals("true", eval("String([...document.querySelectorAll('#screen a')].some(a=>a.href==='tel:0200000000'))"));
        assertEquals("true", eval("String([...document.querySelectorAll('#screen a')].some(a=>a.href==='https://example.invalid/booking'))"));
        eval("[...document.querySelectorAll('#screen button')].find(b=>b.textContent.includes('이용 요청 작성')).click()");
        awaitJs("document.querySelector('#screen .draft')");
        eval("const f=document.querySelector('#screen .draft');"
                + "f.querySelector('[name=service]').value='커트';"
                + "f.querySelector('[name=date]').value='2026-12-12';"
                + "f.querySelector('[name=time]').value='10:00';"
                + "f.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));");
        awaitJs("document.querySelector('#screen').textContent.includes('전송되지 않은 초안')");
        assertEquals("true", eval("String(document.querySelector('#screen').textContent.includes('TEST_ONLY_beauty'))"));
        eval("location.reload(); true");
        awaitJs("document.querySelector('.welcome-card')");
        eval("document.querySelectorAll('#nav button')[3].click()");
        awaitJs("document.querySelector('#screen').textContent.includes('TEST_ONLY_beauty')");
        eval("[...document.querySelectorAll('#screen button')].find(b=>b.textContent==='삭제').click()");
        assertEquals("true", eval("String(document.querySelector('#screen').textContent.includes('저장된 요청 초안 없음'))"));
        eval("location.reload(); true");
        awaitJs("document.querySelector('.welcome-card')");
        eval("document.querySelectorAll('#nav button')[3].click()");
        awaitJs("document.querySelector('#screen').textContent.includes('저장된 요청 초안 없음')");
    }
}

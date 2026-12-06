package com.hitel.mts.portfolio;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** SharedPreferences persistence for the local simulated ledger only. */
public final class AndroidPortfolioStorage implements PortfolioLedger.Storage {
    private static final String PREFS = "mts_simulated_portfolio";
    private static final String SNAPSHOT = "snapshot_json";
    private final SharedPreferences preferences;

    public AndroidPortfolioStorage(Context context) {
        preferences = context.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    @Override public synchronized PortfolioLedger.Snapshot load() {
        String raw = preferences.getString(SNAPSHOT, null);
        if (raw == null || raw.trim().isEmpty()) return null;
        try {
            JSONObject root = new JSONObject(raw);
            long cash = root.getLong("cash");
            Map<String, PortfolioLedger.Position> positions = new LinkedHashMap<>();
            JSONArray positionArray = root.getJSONArray("positions");
            for (int i = 0; i < positionArray.length(); i++) {
                JSONObject item = positionArray.getJSONObject(i);
                PortfolioLedger.Position position = new PortfolioLedger.Position(
                    item.getString("symbol"), item.getString("name"),
                    item.getLong("quantity"), item.getLong("averagePrice"));
                positions.put(position.symbol(), position);
            }
            List<PortfolioLedger.Order> orders = new ArrayList<>();
            JSONArray orderArray = root.getJSONArray("orders");
            for (int i = 0; i < orderArray.length(); i++) {
                JSONObject item = orderArray.getJSONObject(i);
                orders.add(new PortfolioLedger.Order(item.getString("id"),
                    PortfolioLedger.Side.valueOf(item.getString("side")),
                    item.getString("symbol"), item.getString("name"),
                    item.getLong("quantity"), item.getLong("price"),
                    item.getLong("total"), item.getLong("createdAtMillis")));
            }
            Set<String> watchlist = new LinkedHashSet<>();
            JSONArray watchArray = root.getJSONArray("watchlist");
            for (int i = 0; i < watchArray.length(); i++) watchlist.add(watchArray.getString(i));
            return new PortfolioLedger.Snapshot(cash, positions, orders, watchlist);
        } catch (JSONException | IllegalArgumentException e) {
            throw new IllegalStateException("저장된 모의 포트폴리오를 읽을 수 없습니다.", e);
        }
    }

    @Override public synchronized void save(PortfolioLedger.Snapshot snapshot) {
        try {
            JSONObject root = new JSONObject();
            root.put("cash", snapshot.cash());
            JSONArray positions = new JSONArray();
            for (PortfolioLedger.Position position : snapshot.positions().values()) {
                JSONObject item = new JSONObject();
                item.put("symbol", position.symbol());
                item.put("name", position.name());
                item.put("quantity", position.quantity());
                item.put("averagePrice", position.averagePrice());
                positions.put(item);
            }
            root.put("positions", positions);
            JSONArray orders = new JSONArray();
            for (PortfolioLedger.Order order : snapshot.orders()) {
                JSONObject item = new JSONObject();
                item.put("id", order.id());
                item.put("side", order.side().name());
                item.put("symbol", order.symbol());
                item.put("name", order.name());
                item.put("quantity", order.quantity());
                item.put("price", order.price());
                item.put("total", order.total());
                item.put("createdAtMillis", order.createdAtMillis());
                orders.put(item);
            }
            root.put("orders", orders);
            JSONArray watchlist = new JSONArray();
            for (String symbol : snapshot.watchlist()) watchlist.put(symbol);
            root.put("watchlist", watchlist);
            boolean saved = preferences.edit().putString(SNAPSHOT, root.toString()).commit();
            if (!saved) throw new IllegalStateException("모의 포트폴리오 저장에 실패했습니다.");
        } catch (JSONException e) {
            throw new IllegalStateException("모의 포트폴리오를 직렬화하지 못했습니다.", e);
        }
    }
}

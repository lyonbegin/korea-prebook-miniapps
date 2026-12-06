package com.hitel.mts.portfolio;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.LongSupplier;

/** A deterministic, local-only simulated trading ledger. It never contacts a broker. */
public final class PortfolioLedger {
    public enum Side { BUY, SELL }

    public interface Storage {
        Snapshot load();
        void save(Snapshot snapshot);
    }

    public static final class Position {
        private final String symbol;
        private final String name;
        private final long quantity;
        private final long averagePrice;

        public Position(String symbol, String name, long quantity, long averagePrice) {
            if (symbol == null || symbol.trim().isEmpty() || name == null || name.trim().isEmpty()
                    || quantity <= 0 || averagePrice <= 0) {
                throw new IllegalArgumentException("Invalid position");
            }
            this.symbol = symbol;
            this.name = name;
            this.quantity = quantity;
            this.averagePrice = averagePrice;
        }
        public String symbol() { return symbol; }
        public String name() { return name; }
        public long quantity() { return quantity; }
        public long averagePrice() { return averagePrice; }
        public long costBasis() { return Math.multiplyExact(quantity, averagePrice); }
    }

    public static final class Order {
        private final String id;
        private final Side side;
        private final String symbol;
        private final String name;
        private final long quantity;
        private final long price;
        private final long total;
        private final long createdAtMillis;

        public Order(String id, Side side, String symbol, String name, long quantity,
                     long price, long total, long createdAtMillis) {
            this.id = Objects.requireNonNull(id);
            this.side = Objects.requireNonNull(side);
            this.symbol = Objects.requireNonNull(symbol);
            this.name = Objects.requireNonNull(name);
            this.quantity = quantity;
            this.price = price;
            this.total = total;
            this.createdAtMillis = createdAtMillis;
        }
        public String id() { return id; }
        public Side side() { return side; }
        public String symbol() { return symbol; }
        public String name() { return name; }
        public long quantity() { return quantity; }
        public long price() { return price; }
        public long total() { return total; }
        public long createdAtMillis() { return createdAtMillis; }
        public String status() { return "SIMULATED_FILLED"; }
    }

    public static final class Snapshot {
        private final long cash;
        private final Map<String, Position> positions;
        private final List<Order> orders;
        private final Set<String> watchlist;

        public Snapshot(long cash, Map<String, Position> positions, List<Order> orders,
                        Set<String> watchlist) {
            if (cash < 0) throw new IllegalArgumentException("Cash cannot be negative");
            this.cash = cash;
            this.positions = Collections.unmodifiableMap(new LinkedHashMap<>(positions));
            this.orders = Collections.unmodifiableList(new ArrayList<>(orders));
            this.watchlist = Collections.unmodifiableSet(new LinkedHashSet<>(watchlist));
        }
        public long cash() { return cash; }
        public Map<String, Position> positions() { return positions; }
        public List<Order> orders() { return orders; }
        public Set<String> watchlist() { return watchlist; }
        public Position position(String symbol) { return positions.get(symbol); }
    }

    private final Storage storage;
    private final LongSupplier clock;
    private Snapshot state;

    public PortfolioLedger(Storage storage) {
        this(storage, System::currentTimeMillis);
    }

    public PortfolioLedger(Storage storage, LongSupplier clock) {
        this.storage = Objects.requireNonNull(storage);
        this.clock = Objects.requireNonNull(clock);
        Snapshot loaded = storage.load();
        this.state = loaded == null ? initialSnapshot() : copy(loaded);
        if (loaded == null) storage.save(this.state);
    }

    public synchronized Snapshot snapshot() { return copy(state); }

    public synchronized boolean toggleWatchlist(String symbol) {
        if (symbol == null || symbol.trim().isEmpty()) throw new IllegalArgumentException("Symbol required");
        Set<String> nextWatchlist = new LinkedHashSet<>(state.watchlist());
        boolean added;
        if (nextWatchlist.contains(symbol)) {
            nextWatchlist.remove(symbol);
            added = false;
        } else {
            nextWatchlist.add(symbol);
            added = true;
        }
        persist(new Snapshot(state.cash(), state.positions(), state.orders(), nextWatchlist));
        return added;
    }

    public synchronized Order placeOrder(Side side, String symbol, String name, long quantity, long price) {
        Objects.requireNonNull(side, "Order side required");
        if (symbol == null || symbol.trim().isEmpty() || name == null || name.trim().isEmpty())
            throw new IllegalArgumentException("Instrument required");
        if (quantity <= 0 || quantity > 1_000_000L) throw new IllegalArgumentException("Quantity must be 1–1,000,000");
        if (price <= 0) throw new IllegalArgumentException("Price must be positive");
        long total = Math.multiplyExact(quantity, price);
        long nextCash = state.cash();
        Map<String, Position> nextPositions = new LinkedHashMap<>(state.positions());
        Position current = nextPositions.get(symbol);

        if (side == Side.BUY) {
            if (total > nextCash) throw new IllegalStateException("모의 예수금이 부족합니다.");
            long oldQty = current == null ? 0 : current.quantity();
            long oldCost = current == null ? 0 : current.costBasis();
            long newQty = Math.addExact(oldQty, quantity);
            long newCost = Math.addExact(oldCost, total);
            long average = newCost / newQty;
            nextPositions.put(symbol, new Position(symbol, name, newQty, average));
            nextCash -= total;
        } else {
            if (current == null || quantity > current.quantity())
                throw new IllegalStateException("모의 보유 수량이 부족합니다.");
            long remaining = current.quantity() - quantity;
            if (remaining == 0) nextPositions.remove(symbol);
            else nextPositions.put(symbol, new Position(symbol, current.name(), remaining, current.averagePrice()));
            nextCash = Math.addExact(nextCash, total);
        }

        List<Order> nextOrders = new ArrayList<>(state.orders());
        Order order = new Order("SIM-" + (nextOrders.size() + 1), side, symbol, name,
                quantity, price, total, clock.getAsLong());
        nextOrders.add(0, order);
        persist(new Snapshot(nextCash, nextPositions, nextOrders, state.watchlist()));
        return order;
    }

    private void persist(Snapshot next) {
        storage.save(next);
        state = copy(next);
    }

    private static Snapshot copy(Snapshot source) {
        return new Snapshot(source.cash(), source.positions(), source.orders(), source.watchlist());
    }

    private static Snapshot initialSnapshot() {
        Map<String, Position> positions = new LinkedHashMap<>();
        positions.put("005930", new Position("005930", "삼성전자", 12, 70000));
        positions.put("000660", new Position("000660", "SK하이닉스", 4, 180000));
        positions.put("005380", new Position("005380", "현대차", 2, 240000));
        Set<String> watchlist = new LinkedHashSet<>();
        watchlist.add("005930");
        watchlist.add("000660");
        watchlist.add("035420");
        watchlist.add("005380");
        return new Snapshot(22_727_700L, positions, Collections.emptyList(), watchlist);
    }
}

package com.hitel.mts.hub;

import java.util.*;

public final class MtsHub implements AutoCloseable {
    public enum Feature {
        HOME, SEARCH, QUOTES, PORTFOLIO, CHART, STRATEGY, IDEAS, ALERTS,
        AGENT_CATALOG, AGENT_PERFORMANCE, COPY_CONFIGURATION, NEWS, CALENDAR,
        FUNDAMENTALS, DIVIDEND
    }
    public enum Engine { NATIVE, REACT_NATIVE, HYBRID }

    public static final class Instrument {
        private final String market, symbol;
        public Instrument(String market, String symbol) {
            if (market == null || market.trim().isEmpty() || symbol == null || symbol.trim().isEmpty())
                throw new IllegalArgumentException("Market and symbol required");
            this.market = market; this.symbol = symbol;
        }
        public String market() { return market; }
        public String symbol() { return symbol; }
    }
    public static final class Request {
        private final Feature feature;
        private final Instrument instrument;
        private final Map<String,String> parameters;
        public Request(Feature feature, Instrument instrument, Map<String,String> parameters) {
            this.feature = Objects.requireNonNull(feature);
            this.instrument = instrument;
            this.parameters = Collections.unmodifiableMap(new HashMap<>(Objects.requireNonNull(parameters)));
        }
        public Feature feature() { return feature; }
        public Instrument instrument() { return instrument; }
        public Map<String,String> parameters() { return parameters; }
    }
    public static final class Result {
        private final Feature feature;
        private final String moduleId;
        private final Map<String,String> data;
        private final boolean fixture;
        public Result(Feature feature, String moduleId, Map<String,String> data, boolean fixture) {
            this.feature = Objects.requireNonNull(feature);
            this.moduleId = Objects.requireNonNull(moduleId);
            this.data = Collections.unmodifiableMap(new HashMap<>(Objects.requireNonNull(data)));
            this.fixture = fixture;
        }
        public Feature feature() { return feature; }
        public String moduleId() { return moduleId; }
        public Map<String,String> data() { return data; }
        public boolean fixture() { return fixture; }
    }
    public interface Module extends AutoCloseable {
        String id();
        Engine engine();
        Set<Feature> features();
        void initialize();
        java.util.concurrent.CompletionStage<Result> execute(Request request);
        @Override void close();
    }

    private static final Set<String> ACTIVE_MODULES = Collections.unmodifiableSet(new HashSet<>(Arrays.asList(
        "toss", "tradingview", "tickeron", "zulutrade", "investing", "simplywallst", "therich")));
    private final Map<Feature,Module> routes = new EnumMap<>(Feature.class);
    private final Map<String,Module> modules = new LinkedHashMap<>();
    private final Set<Module> initialized = Collections.newSetFromMap(new IdentityHashMap<Module,Boolean>());
    private boolean closed;

    public synchronized void register(Module module) {
        requireOpen();
        Objects.requireNonNull(module);
        String id = Objects.requireNonNull(module.id());
        Set<Feature> features = Collections.unmodifiableSet(new HashSet<>(module.features()));
        if (!ACTIVE_MODULES.contains(id) || features.isEmpty() || modules.containsKey(id))
            throw new IllegalArgumentException("Invalid or duplicate module: " + id);
        for (Feature f : features) {
            if (routes.containsKey(f)) throw new IllegalArgumentException("Duplicate route: " + f);
        }
        modules.put(id,module);
        for (Feature f : features) routes.put(f,module);
    }
    public java.util.concurrent.CompletionStage<Result> execute(Request request) {
        Objects.requireNonNull(request);
        synchronized (this) {
            requireOpen();
            Module module = routes.get(request.feature());
            if (module == null) throw new IllegalStateException("No adapter for " + request.feature());
            if (!initialized.contains(module)) {
                module.initialize();
                initialized.add(module);
            }
            return Objects.requireNonNull(module.execute(request)).thenApply(result -> {
                if (result.feature() != request.feature() || !result.moduleId().equals(module.id()))
                    throw new IllegalStateException("Adapter result does not match dispatch");
                return result;
            });
        }
    }
    public synchronized Set<Feature> availableFeatures() {
        return Collections.unmodifiableSet(new HashSet<>(routes.keySet()));
    }
    private void requireOpen() {
        if (closed) throw new IllegalStateException("Hub closed");
    }
    @Override public synchronized void close() {
        if (closed) return;
        closed = true;
        RuntimeException first = null;
        List<Module> reverse = new ArrayList<>(modules.values());
        Collections.reverse(reverse);
        for (Module m : reverse) {
            if (initialized.contains(m)) {
                try { m.close(); }
                catch (RuntimeException e) {
                    if (first == null) first = e; else first.addSuppressed(e);
                }
            }
        }
        initialized.clear();
        routes.clear();
        modules.clear();
        if (first != null) throw first;
    }
}

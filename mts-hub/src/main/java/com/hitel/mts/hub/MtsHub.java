package com.hitel.mts.hub;

import java.util.*;
import java.util.concurrent.CompletionStage;

/** JVM-only central dispatcher. Implementations must be authorized independently. */
public final class MtsHub implements AutoCloseable {
    public enum Feature {
        HOME, SEARCH, QUOTES, PORTFOLIO, CHART, STRATEGY, IDEAS, ALERTS,
        AGENT_CATALOG, AGENT_PERFORMANCE, COPY_CONFIGURATION,
        NEWS, CALENDAR, FUNDAMENTALS, DIVIDEND
    }
    public enum Engine { NATIVE, REACT_NATIVE, HYBRID }
    public record Instrument(String market, String symbol) {
        public Instrument {
            if (market == null || market.isBlank() || symbol == null || symbol.isBlank())
                throw new IllegalArgumentException("Market and symbol required");
        }
    }
    public record Request(Feature feature, Instrument instrument, Map<String,String> parameters) {
        public Request {
            Objects.requireNonNull(feature);
            parameters = Map.copyOf(parameters);
        }
    }
    public record Result(Feature feature, String moduleId, Map<String,String> data, boolean fixture) {
        public Result {
            Objects.requireNonNull(feature);
            Objects.requireNonNull(moduleId);
            data = Map.copyOf(data);
        }
    }
    public interface Module extends AutoCloseable {
        String id();
        Engine engine();
        Set<Feature> features();
        void initialize();
        CompletionStage<Result> execute(Request request);
        @Override void close();
    }
    private static final Set<String> ACTIVE_MODULES = Set.of(
        "toss", "tradingview", "tickeron", "zulutrade", "investing", "simplywallst", "therich");
    private final Map<Feature,Module> routes = new EnumMap<>(Feature.class);
    private final Map<String,Module> modules = new LinkedHashMap<>();
    private final Set<Module> initialized = Collections.newSetFromMap(new IdentityHashMap<>());
    private boolean closed;

    public synchronized void register(Module module) {
        requireOpen();
        Objects.requireNonNull(module);
        String id = Objects.requireNonNull(module.id());
        Set<Feature> features = Set.copyOf(module.features());
        if (!ACTIVE_MODULES.contains(id) || features.isEmpty() || modules.containsKey(id))
            throw new IllegalArgumentException("Invalid or duplicate module: " + id);
        for (Feature f : features) {
            if (routes.containsKey(f)) throw new IllegalArgumentException("Duplicate route: " + f);
        }
        modules.put(id,module);
        for (Feature f : features) routes.put(f,module);
    }
    public CompletionStage<Result> execute(Request request) {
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
        return Set.copyOf(routes.keySet());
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

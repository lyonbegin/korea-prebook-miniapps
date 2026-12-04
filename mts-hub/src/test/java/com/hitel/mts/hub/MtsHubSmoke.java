package com.hitel.mts.hub;

import java.util.*;
import java.util.concurrent.*;
import static com.hitel.mts.hub.MtsHub.Feature.*;
import static com.hitel.mts.hub.MtsHub.Engine.*;

/** Synthetic adapters only: validates the contract, not third-party application engines. */
public final class MtsHubSmoke {
    static final class Fixture implements MtsHub.Module {
        final String id; final MtsHub.Engine engine; final Set<MtsHub.Feature> features;
        int initialized, executed, closed;
        Fixture(String id,MtsHub.Engine engine,MtsHub.Feature... features){
            this.id=id;this.engine=engine;this.features=Set.of(features);
        }
        public String id(){return id;}
        public MtsHub.Engine engine(){return engine;}
        public Set<MtsHub.Feature> features(){return features;}
        public void initialize(){initialized++;}
        public CompletionStage<MtsHub.Result> execute(MtsHub.Request r){
            if(initialized!=1 || closed!=0) throw new IllegalStateException("Lifecycle failure");
            executed++;
            return CompletableFuture.completedFuture(new MtsHub.Result(r.feature(),id,
                Map.of("symbol",r.instrument().symbol(),"market",r.instrument().market()),true));
        }
        public void close(){closed++;}
    }
    static void check(boolean value,String message){if(!value)throw new AssertionError(message);}
    static void rejects(Runnable action,Class<? extends RuntimeException> kind){
        try{action.run();}catch(RuntimeException e){if(kind.isInstance(e))return;throw e;}
        throw new AssertionError("Expected "+kind.getSimpleName());
    }
    public static void main(String[] args){
        MtsHub hub=new MtsHub();
        List<Fixture> fs=List.of(
            new Fixture("toss",NATIVE,HOME,SEARCH,QUOTES,PORTFOLIO),
            new Fixture("tradingview",HYBRID,CHART,STRATEGY,IDEAS,ALERTS),
            new Fixture("tickeron",HYBRID,AGENT_CATALOG,AGENT_PERFORMANCE),
            new Fixture("zulutrade",REACT_NATIVE,COPY_CONFIGURATION),
            new Fixture("investing",NATIVE,NEWS,CALENDAR),
            new Fixture("simplywallst",HYBRID,FUNDAMENTALS),
            new Fixture("therich",REACT_NATIVE,DIVIDEND));
        for(Fixture f:fs)hub.register(f);
        rejects(()->hub.register(new Fixture("toss",NATIVE,HOME)),IllegalArgumentException.class);
        rejects(()->hub.register(new Fixture("moomoo",NATIVE,HOME)),IllegalArgumentException.class);
        rejects(()->hub.register(new Fixture("etoro",NATIVE,HOME)),IllegalArgumentException.class);
        check(hub.availableFeatures().size()==MtsHub.Feature.values().length,"route coverage");
        MtsHub.Instrument stock=new MtsHub.Instrument("KRX","005930");
        int calls=0;
        for(Fixture f:fs){
            for(MtsHub.Feature feature:f.features()){
                for(int i=0;i<2;i++){
                    MtsHub.Result r=hub.execute(new MtsHub.Request(feature,stock,Map.of())).toCompletableFuture().join();
                    check(r.fixture()&&r.moduleId().equals(f.id)&&r.feature()==feature,"dispatch");
                    check(r.data().get("symbol").equals("005930")&&r.data().get("market").equals("KRX"),"instrument propagation");
                    calls++;
                }
            }
            check(f.initialized==1,"single initialization");
            check(f.executed==2*f.features().size(),"execution count");
            System.out.println("FIXTURE_PASS "+f.id+" routes="+f.features().size());
        }
        hub.close();hub.close();
        for(Fixture f:fs)check(f.closed==1,"single close");
        rejects(()->hub.execute(new MtsHub.Request(HOME,stock,Map.of())),IllegalStateException.class);
        rejects(()->new MtsHub.Instrument("","005930"),IllegalArgumentException.class);
        check(new MtsHub().availableFeatures().isEmpty(),"no adapters by default");
        System.out.println("MTS_HUB_FIXTURE_PASS modules="+fs.size()+" routes="+MtsHub.Feature.values().length+" calls="+calls);
        System.out.println("PRODUCTION_ADAPTERS=0 ANDROID_APK=not_built LIVE_TRADING=disabled");
    }
}

package com.hitel.mts.portfolio;

import org.junit.Before;
import org.junit.Test;

import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

import static org.junit.Assert.*;

public final class PortfolioLedgerTest {
    private static final class MemoryStorage implements PortfolioLedger.Storage {
        PortfolioLedger.Snapshot snapshot;
        boolean failSave;
        int saves;
        public PortfolioLedger.Snapshot load() { return snapshot; }
        public void save(PortfolioLedger.Snapshot value) {
            if (failSave) throw new IllegalStateException("storage unavailable");
            snapshot = value;
            saves++;
        }
    }

    private MemoryStorage storage;
    private PortfolioLedger ledger;

    @Before public void setUp() {
        storage = new MemoryStorage();
        ledger = new PortfolioLedger(storage, () -> 123456789L);
        storage.saves = 0;
    }

    @Test public void seedMatchesVisibleHomeAndPortfolioTotal() {
        PortfolioLedger.Snapshot s = ledger.snapshot();
        long marketValue = 72400L * 12 + 184500L * 4 + 248000L * 2;
        assertEquals(22_727_700L, s.cash());
        assertEquals(2_102_800L, marketValue);
        assertEquals(24_830_500L, s.cash() + marketValue);
        assertEquals(3, s.positions().size());
        assertTrue(s.watchlist().contains("005930"));
    }

    @Test public void buyUpdatesCashPositionAverageCostAndOrderHistory() {
        PortfolioLedger.Order order = ledger.placeOrder(PortfolioLedger.Side.BUY,
            "005930", "삼성전자", 2, 72400L);
        PortfolioLedger.Snapshot s = ledger.snapshot();
        PortfolioLedger.Position p = s.position("005930");
        assertEquals(22_582_900L, s.cash());
        assertEquals(14L, p.quantity());
        assertEquals(70342L, p.averagePrice());
        assertEquals(144800L, order.total());
        assertEquals(123456789L, order.createdAtMillis());
        assertEquals("SIM-1", order.id());
        assertEquals(PortfolioLedger.Side.BUY, s.orders().get(0).side());
        assertEquals(1, storage.saves);
    }

    @Test public void sellUpdatesCashAndRemovesZeroQuantityPosition() {
        PortfolioLedger.Order order = ledger.placeOrder(PortfolioLedger.Side.SELL,
            "005930", "삼성전자", 12, 72400L);
        PortfolioLedger.Snapshot s = ledger.snapshot();
        assertEquals(23_596_500L, s.cash());
        assertNull(s.position("005930"));
        assertEquals(720000L + 480000L, s.position("000660").costBasis() + s.position("005380").costBasis());
        assertEquals(868800L, order.total());
    }

    @Test public void rejectsInsufficientCashAndInsufficientHoldingsWithoutMutation() {
        PortfolioLedger.Snapshot before = ledger.snapshot();
        try {
            ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", 1000, 72400L);
            fail("expected insufficient cash");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("예수금"));
        }
        try {
            ledger.placeOrder(PortfolioLedger.Side.SELL, "005930", "삼성전자", 13, 72400L);
            fail("expected insufficient shares");
        } catch (IllegalStateException expected) {
            assertTrue(expected.getMessage().contains("보유 수량"));
        }
        assertEquals(before.cash(), ledger.snapshot().cash());
        assertTrue(ledger.snapshot().orders().isEmpty());
        assertEquals(12L, ledger.snapshot().position("005930").quantity());
    }

    @Test public void validatesQuantityPriceAndOverflow() {
        assertInvalid(() -> ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", 0, 100L));
        assertInvalid(() -> ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", 1, 0L));
        assertInvalid(() -> ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", 1_000_001L, 100L));
        assertInvalid(() -> ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", Long.MAX_VALUE, 2L));
    }

    @Test public void watchlistTogglePersistsAndCanBeReversed() {
        assertFalse(ledger.snapshot().watchlist().contains("207940"));
        assertTrue(ledger.toggleWatchlist("207940"));
        assertTrue(ledger.snapshot().watchlist().contains("207940"));
        assertFalse(ledger.toggleWatchlist("207940"));
        assertFalse(ledger.snapshot().watchlist().contains("207940"));
    }

    @Test public void restoredLedgerLoadsPreviouslySavedState() {
        ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", 1, 72400L);
        PortfolioLedger restored = new PortfolioLedger(storage, () -> 999L);
        assertEquals(22_655_300L, restored.snapshot().cash());
        assertEquals(13L, restored.snapshot().position("005930").quantity());
        assertEquals(1, restored.snapshot().orders().size());
    }

    @Test public void failedPersistenceDoesNotMutateInMemoryState() {
        PortfolioLedger.Snapshot before = ledger.snapshot();
        storage.failSave = true;
        try {
            ledger.placeOrder(PortfolioLedger.Side.BUY, "005930", "삼성전자", 1, 72400L);
            fail("expected storage error");
        } catch (IllegalStateException expected) {
            assertEquals("storage unavailable", expected.getMessage());
        }
        assertEquals(before.cash(), ledger.snapshot().cash());
        assertEquals(before.position("005930").quantity(), ledger.snapshot().position("005930").quantity());
        assertTrue(ledger.snapshot().orders().isEmpty());
    }

    @Test public void snapshotCollectionsAreImmutable() {
        PortfolioLedger.Snapshot s = ledger.snapshot();
        try { s.watchlist().add("X"); fail("watchlist must be immutable"); }
        catch (UnsupportedOperationException expected) { }
        try { s.positions().clear(); fail("positions must be immutable"); }
        catch (UnsupportedOperationException expected) { }
    }

    private static void assertInvalid(Runnable action) {
        try { action.run(); fail("expected invalid order"); }
        catch (IllegalArgumentException | ArithmeticException expected) { }
    }
}

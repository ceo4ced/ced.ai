use spacetimedb::{ReducerContext, Table, Timestamp};

// ============================================================
// Tables — these store all trading bot state in SpaceTimeDB
// ============================================================

/// Snapshot of the Alpaca account at a point in time.
#[spacetimedb::table(name = account_state, public)]
pub struct AccountState {
    #[primary_key]
    pub id: u64,
    pub equity: String,
    pub cash: String,
    pub buying_power: String,
    pub status: String,
    pub updated_at: Timestamp,
}

/// Current open positions.
#[spacetimedb::table(name = positions, public)]
pub struct Position {
    #[primary_key]
    pub symbol: String,
    pub qty: String,
    pub avg_entry_price: String,
    pub market_value: String,
    pub unrealized_pl: String,
    pub current_price: String,
    pub updated_at: Timestamp,
}

/// Order history log.
#[spacetimedb::table(name = orders, public)]
pub struct Order {
    #[primary_key]
    #[auto_inc]
    pub id: u64,
    pub order_id: String,
    pub symbol: String,
    pub side: String,
    pub qty: String,
    pub order_type: String,
    pub status: String,
    pub filled_avg_price: String,
    pub created_at: Timestamp,
}

/// Market data bars.
#[spacetimedb::table(name = bars, public)]
pub struct Bar {
    #[primary_key]
    #[auto_inc]
    pub id: u64,
    pub symbol: String,
    pub timestamp: String,
    pub open: String,
    pub high: String,
    pub low: String,
    pub close: String,
    pub volume: u64,
}

/// Strategy signals emitted by the bot.
#[spacetimedb::table(name = signals, public)]
pub struct Signal {
    #[primary_key]
    #[auto_inc]
    pub id: u64,
    pub symbol: String,
    pub strategy: String,
    pub action: String,
    pub qty: String,
    pub created_at: Timestamp,
}

/// Bot heartbeat / status for monitoring.
#[spacetimedb::table(name = bot_status, public)]
pub struct BotStatus {
    #[primary_key]
    pub id: u64,
    pub mode: String,
    pub symbols: String,
    pub last_tick_at: Timestamp,
    pub ticks_total: u64,
    pub errors_total: u64,
}

// ============================================================
// Reducers — called by the bot to push state into SpaceTimeDB
// ============================================================

#[spacetimedb::reducer]
pub fn update_account(
    ctx: &ReducerContext,
    equity: String,
    cash: String,
    buying_power: String,
    status: String,
) {
    // Upsert: delete old then insert new
    if let Some(_) = ctx.db.account_state().id().find(0) {
        ctx.db.account_state().id().delete(0);
    }
    ctx.db.account_state().insert(AccountState {
        id: 0,
        equity,
        cash,
        buying_power,
        status,
        updated_at: ctx.timestamp,
    });
}

#[spacetimedb::reducer]
pub fn upsert_position(
    ctx: &ReducerContext,
    symbol: String,
    qty: String,
    avg_entry_price: String,
    market_value: String,
    unrealized_pl: String,
    current_price: String,
) {
    // Delete existing position for this symbol if any
    if let Some(_) = ctx.db.positions().symbol().find(&symbol) {
        ctx.db.positions().symbol().delete(&symbol);
    }
    ctx.db.positions().insert(Position {
        symbol,
        qty,
        avg_entry_price,
        market_value,
        unrealized_pl,
        current_price,
        updated_at: ctx.timestamp,
    });
}

#[spacetimedb::reducer]
pub fn clear_positions(ctx: &ReducerContext) {
    // Remove all positions (called before syncing fresh state)
    let all: Vec<String> = ctx.db.positions().iter().map(|p| p.symbol.clone()).collect();
    for sym in all {
        ctx.db.positions().symbol().delete(&sym);
    }
}

#[spacetimedb::reducer]
pub fn record_order(
    ctx: &ReducerContext,
    order_id: String,
    symbol: String,
    side: String,
    qty: String,
    order_type: String,
    status: String,
    filled_avg_price: String,
) {
    ctx.db.orders().insert(Order {
        id: 0,
        order_id,
        symbol,
        side,
        qty,
        order_type,
        status,
        filled_avg_price,
        created_at: ctx.timestamp,
    });
}

#[spacetimedb::reducer]
pub fn record_bar(
    ctx: &ReducerContext,
    symbol: String,
    timestamp: String,
    open: String,
    high: String,
    low: String,
    close: String,
    volume: u64,
) {
    ctx.db.bars().insert(Bar {
        id: 0,
        symbol,
        timestamp,
        open,
        high,
        low,
        close,
        volume,
    });
}

#[spacetimedb::reducer]
pub fn record_signal(
    ctx: &ReducerContext,
    symbol: String,
    strategy: String,
    action: String,
    qty: String,
) {
    ctx.db.signals().insert(Signal {
        id: 0,
        symbol,
        strategy,
        action,
        qty,
        created_at: ctx.timestamp,
    });
}

#[spacetimedb::reducer]
pub fn update_bot_status(
    ctx: &ReducerContext,
    mode: String,
    symbols: String,
    ticks_total: u64,
    errors_total: u64,
) {
    if let Some(_) = ctx.db.bot_status().id().find(0) {
        ctx.db.bot_status().id().delete(0);
    }
    ctx.db.bot_status().insert(BotStatus {
        id: 0,
        mode,
        symbols,
        last_tick_at: ctx.timestamp,
        ticks_total,
        errors_total,
    });
}

#[spacetimedb::reducer(init)]
pub fn init(ctx: &ReducerContext) {
    ctx.db.bot_status().insert(BotStatus {
        id: 0,
        mode: "initializing".to_string(),
        symbols: "".to_string(),
        last_tick_at: ctx.timestamp,
        ticks_total: 0,
        errors_total: 0,
    });
    log::info!("Alpaca trading bot SpaceTimeDB module initialized");
}

use crate::client::{AlpacaClient, OrderRequest, OrderSide, Signal};
use crate::config::TradingConfig;
use crate::stdb::StdbClient;
use crate::strategy::Strategy;
use anyhow::Result;
use rust_decimal::Decimal;
use rust_decimal::prelude::ToPrimitive;
use std::sync::Arc;
use tracing::{error, info, warn};

pub struct Engine {
    client: Arc<AlpacaClient>,
    config: TradingConfig,
    strategies: Vec<Box<dyn Strategy>>,
    stdb: Option<Arc<StdbClient>>,
    ticks: u64,
    errors: u64,
}

impl Engine {
    pub fn new(
        client: Arc<AlpacaClient>,
        config: TradingConfig,
        strategies: Vec<Box<dyn Strategy>>,
        stdb: Option<Arc<StdbClient>>,
    ) -> Self {
        Self {
            client,
            config,
            strategies,
            stdb,
            ticks: 0,
            errors: 0,
        }
    }

    pub async fn run_once(&mut self) -> Result<()> {
        self.ticks += 1;
        let account = self.client.get_account().await?;
        let equity: Decimal = account.equity.parse()?;
        let buying_power: Decimal = account.buying_power.parse()?;

        info!(
            equity = %equity,
            buying_power = %buying_power,
            "Account snapshot"
        );

        // Push account state to SpaceTimeDB
        if let Some(stdb) = &self.stdb {
            if let Err(e) = stdb
                .update_account(&account.equity, &account.cash, &account.buying_power, &account.status)
                .await
            {
                warn!(error = %e, "Failed to push account state to SpaceTimeDB");
            }

            // Sync positions
            if let Err(e) = self.sync_positions_to_stdb(stdb).await {
                warn!(error = %e, "Failed to sync positions to SpaceTimeDB");
            }
        }

        for symbol in &self.config.symbols {
            if let Err(e) = self.process_symbol(symbol, equity).await {
                self.errors += 1;
                error!(symbol, error = %e, "Failed to process symbol");
            }
        }

        // Update bot status in SpaceTimeDB
        if let Some(stdb) = &self.stdb {
            let mode = "running";
            let symbols = self.config.symbols.join(",");
            if let Err(e) = stdb
                .update_bot_status(mode, &symbols, self.ticks, self.errors)
                .await
            {
                warn!(error = %e, "Failed to update bot status in SpaceTimeDB");
            }
        }

        Ok(())
    }

    async fn sync_positions_to_stdb(&self, stdb: &StdbClient) -> Result<()> {
        stdb.clear_positions().await?;
        let positions = self.client.get_positions().await?;
        for pos in &positions {
            stdb.upsert_position(
                &pos.symbol,
                &pos.qty,
                &pos.avg_entry_price,
                &pos.market_value,
                &pos.unrealized_pl,
                &pos.current_price,
            )
            .await?;
        }
        Ok(())
    }

    async fn process_symbol(&self, symbol: &str, equity: Decimal) -> Result<()> {
        let bars = self.client.get_bars(symbol, "1Min", 100).await?;

        if bars.is_empty() {
            warn!(symbol, "No bars available");
            return Ok(());
        }

        let latest_price = bars.last().unwrap().close;
        info!(symbol, price = %latest_price, bars = bars.len(), "Market data");

        for strategy in &self.strategies {
            let signal = strategy.evaluate(symbol, &bars);
            info!(
                symbol,
                strategy = strategy.name(),
                signal = ?signal,
                "Strategy signal"
            );

            // Record signal in SpaceTimeDB
            if let Some(stdb) = &self.stdb {
                let (action, qty_str) = match &signal {
                    Signal::Buy(q) => ("buy", q.to_string()),
                    Signal::Sell(q) => ("sell", q.to_string()),
                    Signal::Hold => ("hold", "0".to_string()),
                };
                if let Err(e) = stdb
                    .record_signal(symbol, strategy.name(), action, &qty_str)
                    .await
                {
                    warn!(error = %e, "Failed to record signal in SpaceTimeDB");
                }
            }

            match signal {
                Signal::Buy(qty) => {
                    let max_notional =
                        equity * Decimal::try_from(self.config.max_position_pct).unwrap()
                            / Decimal::from(100);
                    let max_qty = max_notional / latest_price;
                    let actual_qty = qty.min(max_qty);

                    if actual_qty <= Decimal::ZERO {
                        warn!(symbol, "Position size too small, skipping buy");
                        continue;
                    }

                    // Check if we already have a position
                    if let Some(pos) = self.client.get_position(symbol).await? {
                        let current_qty: Decimal = pos.qty.parse()?;
                        if current_qty > Decimal::ZERO {
                            info!(symbol, qty = %current_qty, "Already long, skipping buy");
                            continue;
                        }
                    }

                    let rounded_qty = round_qty(actual_qty, symbol);
                    info!(symbol, qty = %rounded_qty, "Submitting BUY order");
                    let order =
                        OrderRequest::market(symbol, rounded_qty, OrderSide::Buy);
                    let result = self.client.submit_order(&order).await?;
                    info!(symbol, order_id = %result.id, status = %result.status, "Order submitted");

                    // Record order in SpaceTimeDB
                    if let Some(stdb) = &self.stdb {
                        if let Err(e) = stdb
                            .record_order(
                                &result.id,
                                symbol,
                                "buy",
                                &rounded_qty.to_string(),
                                &result.order_type,
                                &result.status,
                                &result.filled_avg_price.as_deref().unwrap_or(""),
                            )
                            .await
                        {
                            warn!(error = %e, "Failed to record order in SpaceTimeDB");
                        }
                    }
                }
                Signal::Sell(qty) => {
                    // Only sell if we have a position
                    match self.client.get_position(symbol).await? {
                        Some(pos) => {
                            let current_qty: Decimal = pos.qty.parse()?;
                            if current_qty <= Decimal::ZERO {
                                info!(symbol, "No position to sell");
                                continue;
                            }
                            let sell_qty = qty.min(current_qty);
                            let rounded_qty = round_qty(sell_qty, symbol);
                            info!(symbol, qty = %rounded_qty, "Submitting SELL order");
                            let order =
                                OrderRequest::market(symbol, rounded_qty, OrderSide::Sell);
                            let result = self.client.submit_order(&order).await?;
                            info!(
                                symbol,
                                order_id = %result.id,
                                status = %result.status,
                                "Order submitted"
                            );

                            // Record order in SpaceTimeDB
                            if let Some(stdb) = &self.stdb {
                                if let Err(e) = stdb
                                    .record_order(
                                        &result.id,
                                        symbol,
                                        "sell",
                                        &rounded_qty.to_string(),
                                        &result.order_type,
                                        &result.status,
                                        &result.filled_avg_price.as_deref().unwrap_or(""),
                                    )
                                    .await
                                {
                                    warn!(error = %e, "Failed to record order in SpaceTimeDB");
                                }
                            }
                        }
                        None => {
                            info!(symbol, "No position to sell");
                        }
                    }
                }
                Signal::Hold => {}
            }
        }

        Ok(())
    }

    pub async fn show_status(&self) -> Result<()> {
        let account = self.client.get_account().await?;
        println!("=== Account ===");
        println!("  Equity:       {}", account.equity);
        println!("  Cash:         {}", account.cash);
        println!("  Buying Power: {}", account.buying_power);
        println!("  Status:       {}", account.status);

        let positions = self.client.get_positions().await?;
        if positions.is_empty() {
            println!("\nNo open positions.");
        } else {
            println!("\n=== Positions ===");
            for pos in &positions {
                println!(
                    "  {} | {} shares @ {} | P&L: {} | Market Value: {}",
                    pos.symbol, pos.qty, pos.avg_entry_price, pos.unrealized_pl, pos.market_value
                );
            }
        }

        let orders = self.client.get_orders("open", 10).await?;
        if orders.is_empty() {
            println!("\nNo open orders.");
        } else {
            println!("\n=== Open Orders ===");
            for ord in &orders {
                println!(
                    "  {} | {} {} | {} | status: {}",
                    ord.id, ord.side, ord.symbol, ord.order_type, ord.status
                );
            }
        }

        Ok(())
    }
}

fn round_qty(qty: Decimal, symbol: &str) -> Decimal {
    if symbol.contains('/') {
        // Crypto: allow fractional
        qty.round_dp(6)
    } else {
        // Stocks: whole shares
        Decimal::from(qty.to_u64().unwrap_or(1).max(1))
    }
}

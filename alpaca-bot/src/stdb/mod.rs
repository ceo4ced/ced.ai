use anyhow::{Context, Result};
use reqwest::Client;
use serde_json::json;
use tracing::{debug, warn};

/// Lightweight client that pushes state to SpaceTimeDB by calling reducers
/// via the HTTP API. No SDK codegen required.
pub struct StdbClient {
    http: Client,
    base_url: String,
    database: String,
}

impl StdbClient {
    pub fn new(host: &str, database: &str) -> Result<Self> {
        Ok(Self {
            http: Client::new(),
            base_url: host.trim_end_matches('/').to_string(),
            database: database.to_string(),
        })
    }

    /// Call a reducer on the SpaceTimeDB module.
    async fn call_reducer(&self, reducer: &str, args: serde_json::Value) -> Result<()> {
        let url = format!(
            "{}/database/{}/call/{}",
            self.base_url, self.database, reducer
        );
        let resp = self
            .http
            .post(&url)
            .header("Content-Type", "application/json")
            .body(args.to_string())
            .send()
            .await
            .context("SpaceTimeDB request failed")?;

        if !resp.status().is_success() {
            let status = resp.status();
            let body = resp.text().await.unwrap_or_default();
            warn!(reducer, %status, body, "SpaceTimeDB reducer call failed");
            anyhow::bail!("SpaceTimeDB reducer {} returned {}", reducer, status);
        }

        debug!(reducer, "SpaceTimeDB reducer call succeeded");
        Ok(())
    }

    // --- Public methods matching the module's reducers ---

    pub async fn update_account(
        &self,
        equity: &str,
        cash: &str,
        buying_power: &str,
        status: &str,
    ) -> Result<()> {
        self.call_reducer(
            "update_account",
            json!([equity, cash, buying_power, status]),
        )
        .await
    }

    pub async fn upsert_position(
        &self,
        symbol: &str,
        qty: &str,
        avg_entry_price: &str,
        market_value: &str,
        unrealized_pl: &str,
        current_price: &str,
    ) -> Result<()> {
        self.call_reducer(
            "upsert_position",
            json!([symbol, qty, avg_entry_price, market_value, unrealized_pl, current_price]),
        )
        .await
    }

    pub async fn clear_positions(&self) -> Result<()> {
        self.call_reducer("clear_positions", json!([])).await
    }

    pub async fn record_order(
        &self,
        order_id: &str,
        symbol: &str,
        side: &str,
        qty: &str,
        order_type: &str,
        status: &str,
        filled_avg_price: &str,
    ) -> Result<()> {
        self.call_reducer(
            "record_order",
            json!([order_id, symbol, side, qty, order_type, status, filled_avg_price]),
        )
        .await
    }

    pub async fn record_signal(
        &self,
        symbol: &str,
        strategy: &str,
        action: &str,
        qty: &str,
    ) -> Result<()> {
        self.call_reducer("record_signal", json!([symbol, strategy, action, qty]))
            .await
    }

    pub async fn update_bot_status(
        &self,
        mode: &str,
        symbols: &str,
        ticks_total: u64,
        errors_total: u64,
    ) -> Result<()> {
        self.call_reducer(
            "update_bot_status",
            json!([mode, symbols, ticks_total, errors_total]),
        )
        .await
    }
}

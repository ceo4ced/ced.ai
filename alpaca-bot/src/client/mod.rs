mod models;

pub use models::*;

use crate::config::AlpacaConfig;
use anyhow::{Context, Result};
use reqwest::Client;
use rust_decimal::Decimal;

pub struct AlpacaClient {
    http: Client,
    config: AlpacaConfig,
}

impl AlpacaClient {
    pub fn new(config: &AlpacaConfig) -> Result<Self> {
        let http = Client::builder()
            .default_headers({
                let mut headers = reqwest::header::HeaderMap::new();
                headers.insert(
                    "APCA-API-KEY-ID",
                    config.api_key.parse().context("invalid api key")?,
                );
                headers.insert(
                    "APCA-API-SECRET-KEY",
                    config.api_secret.parse().context("invalid api secret")?,
                );
                headers
            })
            .build()?;

        Ok(Self {
            http,
            config: config.clone(),
        })
    }

    // --- Account ---

    pub async fn get_account(&self) -> Result<Account> {
        let url = format!("{}/v2/account", self.config.base_url());
        let resp = self.http.get(&url).send().await?.error_for_status()?;
        Ok(resp.json().await?)
    }

    // --- Positions ---

    pub async fn get_positions(&self) -> Result<Vec<Position>> {
        let url = format!("{}/v2/positions", self.config.base_url());
        let resp = self.http.get(&url).send().await?.error_for_status()?;
        Ok(resp.json().await?)
    }

    pub async fn get_position(&self, symbol: &str) -> Result<Option<Position>> {
        let url = format!("{}/v2/positions/{}", self.config.base_url(), symbol);
        let resp = self.http.get(&url).send().await?;
        if resp.status() == reqwest::StatusCode::NOT_FOUND {
            return Ok(None);
        }
        let pos = resp.error_for_status()?.json().await?;
        Ok(Some(pos))
    }

    // --- Orders ---

    pub async fn submit_order(&self, order: &OrderRequest) -> Result<Order> {
        let url = format!("{}/v2/orders", self.config.base_url());
        let resp = self
            .http
            .post(&url)
            .json(order)
            .send()
            .await?
            .error_for_status()?;
        Ok(resp.json().await?)
    }

    pub async fn get_orders(&self, status: &str, limit: u32) -> Result<Vec<Order>> {
        let url = format!(
            "{}/v2/orders?status={}&limit={}",
            self.config.base_url(),
            status,
            limit
        );
        let resp = self.http.get(&url).send().await?.error_for_status()?;
        Ok(resp.json().await?)
    }

    pub async fn cancel_all_orders(&self) -> Result<()> {
        let url = format!("{}/v2/orders", self.config.base_url());
        self.http.delete(&url).send().await?.error_for_status()?;
        Ok(())
    }

    // --- Market Data ---

    pub async fn get_bars(
        &self,
        symbol: &str,
        timeframe: &str,
        limit: u32,
    ) -> Result<Vec<Bar>> {
        let is_crypto = symbol.contains('/');
        let base = self.config.data_url();
        let url = if is_crypto {
            format!(
                "{}/v1beta3/crypto/us/bars?symbols={}&timeframe={}&limit={}",
                base, symbol, timeframe, limit
            )
        } else {
            format!(
                "{}/v2/stocks/{}/bars?timeframe={}&limit={}",
                base, symbol, timeframe, limit
            )
        };
        let resp = self.http.get(&url).send().await?.error_for_status()?;
        let body: serde_json::Value = resp.json().await?;

        if is_crypto {
            let bars_val = body
                .get("bars")
                .and_then(|b| b.get(symbol))
                .cloned()
                .unwrap_or(serde_json::Value::Array(vec![]));
            Ok(serde_json::from_value(bars_val)?)
        } else {
            let bars_val = body
                .get("bars")
                .cloned()
                .unwrap_or(serde_json::Value::Array(vec![]));
            Ok(serde_json::from_value(bars_val)?)
        }
    }

    pub async fn get_latest_quote(&self, symbol: &str) -> Result<Decimal> {
        let is_crypto = symbol.contains('/');
        let base = self.config.data_url();
        let url = if is_crypto {
            format!(
                "{}/v1beta3/crypto/us/latest/quotes?symbols={}",
                base, symbol
            )
        } else {
            format!("{}/v2/stocks/{}/quotes/latest", base, symbol)
        };
        let resp = self.http.get(&url).send().await?.error_for_status()?;
        let body: serde_json::Value = resp.json().await?;

        if is_crypto {
            let ap = body["quotes"][symbol]["ap"]
                .as_str()
                .unwrap_or("0")
                .parse::<Decimal>()?;
            Ok(ap)
        } else {
            let ap = body["quote"]["ap"]
                .as_str()
                .unwrap_or("0")
                .parse::<Decimal>()?;
            Ok(ap)
        }
    }
}

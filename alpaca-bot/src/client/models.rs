use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
pub struct Account {
    pub id: String,
    pub status: String,
    pub currency: String,
    pub cash: String,
    pub portfolio_value: String,
    pub buying_power: String,
    pub equity: String,
}

#[derive(Debug, Deserialize)]
pub struct Position {
    pub symbol: String,
    pub qty: String,
    pub side: String,
    pub market_value: String,
    pub avg_entry_price: String,
    pub unrealized_pl: String,
    pub current_price: String,
}

#[derive(Debug, Serialize)]
pub struct OrderRequest {
    pub symbol: String,
    pub qty: Option<String>,
    pub notional: Option<String>,
    pub side: OrderSide,
    #[serde(rename = "type")]
    pub order_type: OrderType,
    pub time_in_force: TimeInForce,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub limit_price: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub stop_price: Option<String>,
}

impl OrderRequest {
    pub fn market(symbol: &str, qty: Decimal, side: OrderSide) -> Self {
        Self {
            symbol: symbol.to_string(),
            qty: Some(qty.to_string()),
            notional: None,
            side,
            order_type: OrderType::Market,
            time_in_force: if symbol.contains('/') {
                TimeInForce::Gtc
            } else {
                TimeInForce::Day
            },
            limit_price: None,
            stop_price: None,
        }
    }

    pub fn limit(symbol: &str, qty: Decimal, side: OrderSide, price: Decimal) -> Self {
        Self {
            symbol: symbol.to_string(),
            qty: Some(qty.to_string()),
            notional: None,
            side,
            order_type: OrderType::Limit,
            time_in_force: if symbol.contains('/') {
                TimeInForce::Gtc
            } else {
                TimeInForce::Day
            },
            limit_price: Some(price.to_string()),
            stop_price: None,
        }
    }
}

#[derive(Debug, Serialize, Deserialize, Clone, Copy, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum OrderSide {
    Buy,
    Sell,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum OrderType {
    Market,
    Limit,
    Stop,
    #[serde(rename = "stop_limit")]
    StopLimit,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum TimeInForce {
    Day,
    Gtc,
    Ioc,
    Fok,
}

#[derive(Debug, Deserialize)]
pub struct Order {
    pub id: String,
    pub symbol: String,
    pub qty: Option<String>,
    pub side: String,
    pub status: String,
    #[serde(rename = "type")]
    pub order_type: String,
    pub filled_avg_price: Option<String>,
    pub filled_qty: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct Bar {
    #[serde(rename = "t")]
    pub timestamp: String,
    #[serde(rename = "o")]
    pub open: Decimal,
    #[serde(rename = "h")]
    pub high: Decimal,
    #[serde(rename = "l")]
    pub low: Decimal,
    #[serde(rename = "c")]
    pub close: Decimal,
    #[serde(rename = "v")]
    pub volume: u64,
}

/// What the strategy wants the engine to do.
#[derive(Debug, Clone, PartialEq)]
pub enum Signal {
    Buy(Decimal),
    Sell(Decimal),
    Hold,
}

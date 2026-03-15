use serde::Deserialize;
use std::path::Path;

#[derive(Debug, Clone, Deserialize)]
pub struct Config {
    pub alpaca: AlpacaConfig,
    pub trading: TradingConfig,
    pub spacetimedb: Option<SpacetimeDbConfig>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct SpacetimeDbConfig {
    pub host: String,
    pub database: String,
    #[serde(default = "default_true")]
    pub enabled: bool,
}

#[derive(Debug, Clone, Deserialize)]
pub struct AlpacaConfig {
    pub api_key: String,
    pub api_secret: String,
    #[serde(default = "default_false")]
    pub live: bool,
}

#[derive(Debug, Clone, Deserialize)]
pub struct TradingConfig {
    pub symbols: Vec<String>,
    #[serde(default = "default_interval")]
    pub interval_secs: u64,
    #[serde(default = "default_max_position_pct")]
    pub max_position_pct: f64,
}

fn default_false() -> bool {
    false
}

fn default_true() -> bool {
    true
}

fn default_interval() -> u64 {
    60
}

fn default_max_position_pct() -> f64 {
    5.0
}

impl AlpacaConfig {
    pub fn base_url(&self) -> &str {
        if self.live {
            "https://api.alpaca.markets"
        } else {
            "https://paper-api.alpaca.markets"
        }
    }

    pub fn data_url(&self) -> &str {
        "https://data.alpaca.markets"
    }
}

impl Config {
    pub fn load(path: &Path) -> anyhow::Result<Self> {
        let contents = std::fs::read_to_string(path)?;
        let config: Config = toml::from_str(&contents)?;
        Ok(config)
    }
}

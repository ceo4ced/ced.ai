mod client;
mod config;
mod engine;
mod stdb;
mod strategy;

use crate::client::AlpacaClient;
use crate::config::Config;
use crate::engine::Engine;
use crate::stdb::StdbClient;
use crate::strategy::{SmaCrossover, Strategy};
use anyhow::Result;
use clap::{Parser, Subcommand};
use std::path::PathBuf;
use std::sync::Arc;
use tracing::info;

#[derive(Parser)]
#[command(name = "alpaca-bot", about = "Alpaca trading bot with pluggable strategies")]
struct Cli {
    /// Path to config file
    #[arg(short, long, default_value = "config.toml")]
    config: PathBuf,

    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Run the trading bot continuously
    Run,
    /// Run the trading bot once (single tick)
    Once,
    /// Show account status and positions
    Status,
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "alpaca_bot=info".into()),
        )
        .init();

    let cli = Cli::parse();
    let config = Config::load(&cli.config)?;

    let mode = if config.alpaca.live { "LIVE" } else { "PAPER" };
    info!(mode, "Starting alpaca-bot");

    let client = Arc::new(AlpacaClient::new(&config.alpaca)?);

    // Initialize SpaceTimeDB client if configured
    let stdb = match &config.spacetimedb {
        Some(stdb_config) if stdb_config.enabled => {
            info!(
                host = %stdb_config.host,
                database = %stdb_config.database,
                "Connecting to SpaceTimeDB"
            );
            match StdbClient::new(&stdb_config.host, &stdb_config.database) {
                Ok(client) => {
                    info!("SpaceTimeDB client initialized");
                    Some(Arc::new(client))
                }
                Err(e) => {
                    tracing::warn!(error = %e, "Failed to create SpaceTimeDB client, continuing without it");
                    None
                }
            }
        }
        _ => {
            info!("SpaceTimeDB not configured, running without state sync");
            None
        }
    };

    let strategies: Vec<Box<dyn Strategy>> = vec![
        Box::new(SmaCrossover::new(10, 30)),
    ];

    let mut engine = Engine::new(client, config.trading.clone(), strategies, stdb);

    match cli.command {
        Command::Status => {
            engine.show_status().await?;
        }
        Command::Once => {
            engine.run_once().await?;
        }
        Command::Run => {
            info!(interval_secs = config.trading.interval_secs, "Entering trading loop");
            loop {
                if let Err(e) = engine.run_once().await {
                    tracing::error!(error = %e, "Tick failed");
                }
                tokio::time::sleep(std::time::Duration::from_secs(config.trading.interval_secs))
                    .await;
            }
        }
    }

    Ok(())
}

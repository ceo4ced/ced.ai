mod sma_crossover;

pub use sma_crossover::SmaCrossover;

use crate::client::{Bar, Signal};
use async_trait::async_trait;

/// Trait for pluggable trading strategies.
///
/// Implement this trait to create a new strategy. The engine calls `evaluate`
/// on each tick with recent bar data for a given symbol.
#[async_trait]
pub trait Strategy: Send + Sync {
    /// Human-readable name of the strategy.
    fn name(&self) -> &str;

    /// Evaluate the bars and return a trading signal.
    fn evaluate(&self, symbol: &str, bars: &[Bar]) -> Signal;
}

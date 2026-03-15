use crate::client::{Bar, Signal};
use crate::strategy::Strategy;
use async_trait::async_trait;
use rust_decimal::Decimal;


/// Simple Moving Average crossover strategy.
///
/// Generates a Buy signal when the short SMA crosses above the long SMA,
/// and a Sell signal when it crosses below.
pub struct SmaCrossover {
    pub short_period: usize,
    pub long_period: usize,
}

impl SmaCrossover {
    pub fn new(short_period: usize, long_period: usize) -> Self {
        assert!(short_period < long_period, "short period must be < long period");
        Self {
            short_period,
            long_period,
        }
    }
}

fn sma(bars: &[Bar], period: usize) -> Option<Decimal> {
    if bars.len() < period {
        return None;
    }
    let slice = &bars[bars.len() - period..];
    let sum: Decimal = slice.iter().map(|b| b.close).sum();
    let count = Decimal::from(period);
    Some(sum / count)
}

#[async_trait]
impl Strategy for SmaCrossover {
    fn name(&self) -> &str {
        "SMA Crossover"
    }

    fn evaluate(&self, _symbol: &str, bars: &[Bar]) -> Signal {
        if bars.len() < self.long_period + 1 {
            return Signal::Hold;
        }

        let current_short = sma(bars, self.short_period);
        let current_long = sma(bars, self.long_period);

        let prev_bars = &bars[..bars.len() - 1];
        let prev_short = sma(prev_bars, self.short_period);
        let prev_long = sma(prev_bars, self.long_period);

        match (current_short, current_long, prev_short, prev_long) {
            (Some(cs), Some(cl), Some(ps), Some(pl)) => {
                // Bullish crossover: short was below long, now above
                if ps <= pl && cs > cl {
                    let qty = Decimal::ONE;
                    return Signal::Buy(qty);
                }

                // Bearish crossover: short was above long, now below
                if ps >= pl && cs < cl {
                    let qty = Decimal::ONE;
                    return Signal::Sell(qty);
                }

                Signal::Hold
            }
            _ => Signal::Hold,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn make_bar(close: f64) -> Bar {
        Bar {
            timestamp: String::new(),
            open: Decimal::ZERO,
            high: Decimal::ZERO,
            low: Decimal::ZERO,
            close: Decimal::try_from(close).unwrap(),
            volume: 0,
        }
    }

    #[test]
    fn test_hold_when_not_enough_data() {
        let strat = SmaCrossover::new(3, 5);
        let bars: Vec<Bar> = (0..5).map(|i| make_bar(100.0 + i as f64)).collect();
        assert_eq!(strat.evaluate("TEST", &bars), Signal::Hold);
    }

    #[test]
    fn test_buy_signal_on_bullish_crossover() {
        let strat = SmaCrossover::new(2, 4);
        // Prev SMA(2)=10.5 < SMA(4)=12, Current SMA(2)=14.5 > SMA(4)=12.75
        let prices = vec![20.0, 18.0, 15.0, 12.0, 10.0, 11.0, 18.0];
        let bars: Vec<Bar> = prices.into_iter().map(make_bar).collect();
        let signal = strat.evaluate("TEST", &bars);
        assert!(matches!(signal, Signal::Buy(_)));
    }

    #[test]
    fn test_sell_signal_on_bearish_crossover() {
        let strat = SmaCrossover::new(2, 4);
        // Prev SMA(2)=18.5 > SMA(4)=17.5, Current SMA(2)=13.5 < SMA(4)=16.25
        let prices = vec![5.0, 8.0, 15.0, 18.0, 20.0, 17.0, 10.0];
        let bars: Vec<Bar> = prices.into_iter().map(make_bar).collect();
        let signal = strat.evaluate("TEST", &bars);
        assert!(matches!(signal, Signal::Sell(_)));
    }
}

//! The logical clock: a single AtomicU64 (the doc's whole clock
//! implementation — "the logical clock is a single atomic u64").
//!
//! Last-writer-wins runs on the plan journal's logical clock seq, NOT wall
//! time: every accepted op advances seq by exactly 1, so the journal is
//! total-ordered.  `tick` is called on every accepted op or merge; the
//! returned value is that op's seq.  Monotonic by construction — the
//! atomic compare-exchange never moves backwards.

use std::sync::atomic::{AtomicU64, Ordering};

/// The journal's total order.  The whole clock is one AtomicU64:
/// no wall time anywhere in the merge path (case 3's LWW reads seq,
/// not a timestamp).
pub struct LogicalClock {
    seq: AtomicU64,
}

impl LogicalClock {
    /// A fresh journal starts at 0 (the first accepted op ticks to 1).
    pub fn new() -> Self {
        Self {
            seq: AtomicU64::new(0),
        }
    }

    /// Start from a journal recovered from the archive (resume point):
    /// the next tick lands at `start` + 1, never below it.
    pub fn from_seq(start: u64) -> Self {
        Self {
            seq: AtomicU64::new(start),
        }
    }

    /// The next seq: monotonic, the journal's total order.
    pub fn tick(&self) -> u64 {
        // fetch_add returns the PREVIOUS value; the op owns seq+1.  Release
        // ordering so a later seq read sees this tick's value.
        self.seq.fetch_add(1, Ordering::SeqCst) + 1
    }

    /// The highest seq ever assigned (0 on a fresh journal).  The total
    /// order law the P1 gate checks: strictly monotonic, never a drop.
    pub fn current(&self) -> u64 {
        self.seq.load(Ordering::SeqCst)
    }
}

impl Default for LogicalClock {
    fn default() -> Self {
        Self::new()
    }
}

//! The Rust orchestrator core (docs/design/DETACHED_VIEWPORT_2026-12-22.md,
//! section 3 — THE CRDT MERGE LAYER).
//!
//! This crate is the hot merge path: 60 agents x 2 ops/s x 500-vertex-range
//! diffs = ~60,000 vertex diffs/sec steady state (the doc's WHY-Rust ruling).
//! The single-writer ownership law (SYSTEM_DESIGN section 7, extended to the
//! merge layer) means the OwnershipMap is authoritative in exactly this
//! process — case 4 is decidable because it is NOT a distributed registry.
//!
//! Module layout (the doc's exact type/function names):
//!   clock      — LogicalClock: a single AtomicU64, the journal's total order.
//!   gn_table   — GnNodeTable trait + NoopGnNodeTable (the case-5 stub;
//!                19b's catalog output drops in as a real impl, no
//!                re-architecture — the version-table-as-fringe doctrine).
//!   ownership  — OwnershipMap (declare/resolve): case 4 is refused HERE,
//!                at plan time, before any op runs (the doc's P2 gate:
//!                refusal BEFORE merge time is the Bob-gap argument).
//!   merge      — Snapshot (CoW page tree) with diff/apply, Conflict/
//!                ConflictKind, and the free merge(a, b, om, clock).
//!   census     — export_census: the object/prop/vertex-range census in the
//!                committed 517ada5 manifest schema, so the Python gate
//!                engine (src/blagent/check/expect.py + the eido assembly
//!                layer) runs I1-I3 against it without a translation layer.

pub mod census;
pub mod clock;
pub mod gn_table;
pub mod merge;
pub mod ownership;

pub use census::export_census;
pub use clock::LogicalClock;
pub use gn_table::{GnNodeId, GnNodeTable, NoopGnNodeTable};
pub use merge::{Merged, Snapshot};
pub use ownership::{
    AgentId, Conflict, ConflictKind, ConflictReport, ObjectId, OwnershipMap, Plan, PlanGrant,
    PropKey, ValueRef, VertexRange,
};
pub use merge::{Diff, ObjectDiff};

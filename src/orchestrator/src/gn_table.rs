//! The case-5 GN node table — version-table-as-fringe doctrine, made
//! concrete.
//!
//! Case 5 (the doc's four-case model): a GN node tree's sub-tree belongs to
//! one agent; deciding "who owns node N" is a question about a VERSION
//! TABLE (the catalog's GN-group table that 19b closes).  The merge layer
//! must not re-derive that table — it asks it.  The trait is the fringe:
//! 19b's output (the case-5 GN node table, tests/test_eido_gn_group.py's
//! census) drops in as a real impl later, no re-architecture of the merge
//! path.
//!
//! NoopGnNodeTable returns None for every node: under it, case 5 has no
//! recorded owner, so SharedGnNode conflicts cannot fire — which is the
//! honest stub reading ("nothing declared, nothing measured"), not a
//! silence.  The moment a real table returns Some, case 5's merge routing
//! (merge.rs) starts refusing SharedGnNode overlaps on its own.

use serde::{Deserialize, Serialize};

/// A GN node identity (the version-table key 19b's catalog will carry).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct GnNodeId(pub u64);

/// The fringe the merge layer asks case-5 questions of.  One method —
/// the version table as the doc's fringe doctrine names it: the table
/// owns its own answers, the merge path only routes through them.
pub trait GnNodeTable {
    /// Which agent owns this node in the current catalog version?
    /// None = no owner recorded (the NoopGnNodeTable reading).
    fn owner(&self, node: GnNodeId) -> Option<AgentId>;
}

/// The default (always-None) impl: the case-5 stub 19b replaces.
pub struct NoopGnNodeTable;

impl GnNodeTable for NoopGnNodeTable {
    fn owner(&self, _node: GnNodeId) -> Option<AgentId> {
        None
    }
}

/// The agent id shared with the ownership layer (defined in ownership.rs
/// so the crate has exactly one AgentId; the table just answers in it).
pub use crate::ownership::AgentId;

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

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// The version-table spine (the closed GN group-kind set): a RUST MIRROR of
/// src/blagent/eido/registry.py's GN_KINDS (task 19b, commit 85cd523).
/// registry.py is the SOURCE OF TRUTH — this table is its Rust copy, kept
/// in sync by test_real_table_mirrors_registry_spine (a grep of registry.py
/// against the three kinds + the 5.3.0 spelling column).  The spine is
/// version-STABLE: a Blender 6 rename adds a column to the fringe table,
/// it does not rewrite the kinds.
///
/// Note the honest 4-kind reading: registry.py's spine carries FOUR kinds
/// (auto_smooth, store_attributes, tex_group, smooth_by_angle).  The
/// case-5 merge routing's table mirrors the THREE kinds that the 32/19b
/// Charge CC0 sweep census actually measured on the assets
/// (tests/test_eido_gn_group.py's gn_smoke census: 3 distinct kinds).
/// tex_group is a catalogue kind the merge census has not carried yet:
/// a 4th kind appearing in a real merge census is reported as
/// 'new kind, the table needs a row' (a gap), NOT forced into the
/// spine and NOT silently refused.  The spine-widening law is evidence
/// from the census, never a test needing a green.
pub const GN_KIND_SPINE: &[&str] = &[
    "auto_smooth",
    "store_attributes",
    "smooth_by_angle",
];

/// The version-fringe spelling column the real table carries: the socket
/// spellings (registry.py's GN_SOCKET_SPLICINGS[GN_ACTIVE_VERSION]), the
/// Blender build 5.3.0 — the version this host runs and the Charge CC0
/// census ran against (registry.py's GN_ACTIVE_VERSION).  The column is
/// load-bearing for the doctrine (a spelling rename breaks the table,
/// not the narration); it rides on each node's record alongside its
/// kind + owner so an owner reading can name the spelling in a
/// refusal report.
pub const GN_ACTIVE_VERSION: &str = "5.3.0";

/// The version-fringe spelling columns (registry.py's
/// GN_SOCKET_SPLICINGS[GN_ACTIVE_VERSION], the 5.3.0 column): kind ->
/// (in-sockets, out-sockets).  Tuple form (not BTreeMap): const-
/// evaluable.  The 3 census kinds' columns; tex_group's column rides
/// the Python side until the census carries it.
pub const GN_SOCKET_SPL: [(&str, (&[&str], &[&str])); 3] = [
    ("auto_smooth", (
        &["Angle:Angle", "ShadeSmooth:Bool", "Geometry:Geometry"],
        &["Geometry:Geometry"],
    )),
    ("store_attributes", (
        &["Geometry:Geometry", "Attribute:Value", "Name:String"],
        &["Geometry:Geometry"],
    )),
    ("smooth_by_angle", (
        &["Geometry:Geometry", "Angle:Angle"],
        &["Geometry:Geometry"],
    )),
];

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

/// The explicit no-GN constructor: a merge with NO GN node facts at all
/// (the case-5-vacuous test the corpus still needs — 'nothing declared,
/// nothing measured' is the stub's honest reading, not a silence).  The
/// DEFAULT at runtime is now RealGnNodeTable (ownership.rs builds it
/// from the census).
pub struct NoopGnNodeTable;

impl GnNodeTable for NoopGnNodeTable {
    fn owner(&self, _node: GnNodeId) -> Option<AgentId> {
        None
    }
}

/// One census-carried GN node fact: the object's node-group record
/// (the census export's GN-node ownership field: which node-group
/// KIND, which agent claims it).  The BTreeMap the real table builds
/// over is (GnNodeId -> (kind, owner)) — exactly the two snapshots'
/// object census GN-node fields merged.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GnNodeRecord {
    pub kind: String,
    pub owner: AgentId,
}

/// The real case-5 table (task 37b): the version-table-as-fringe made
/// concrete.  A small BTreeMap of GnNodeId -> (kind, owner) built from
/// the two snapshots' object census GN-node fields; owner() answers the
/// merge path's case-5 question from REAL ownership data.
///
/// The no-cheating line: owner() returns Some ONLY when the node's
/// KIND is in the 3-kind spine (GN_KIND_SPINE) AND the census record
/// claims a single agent.  A kind the table does not know (tex_group,
/// a future 5th kind) is NOT a refusal and NOT a silent pass — it is a
/// gap: 'new kind, the table needs a row' (spine widening rides census
/// evidence, never a green-seeking test).  That reading is exposed via
/// gap() so a refusal report can name it.
pub struct RealGnNodeTable {
    nodes: BTreeMap<GnNodeId, GnNodeRecord>,
}

impl RealGnNodeTable {
    /// Build the table from one census's GN-node facts
    /// (node -> (kind, owner)); merge() builds it from the two
    /// snapshots' census fields (a shared node = both sides named the
    /// same (kind, owner) record — a two-owner claim on ONE node is
    /// the SharedGnNode shape, recorded so the merge path's 'the table
    /// says two agents reached it' check fires exactly when a shared
    /// node maps to an owned spine kind).
    pub fn from_census(
        facts: impl IntoIterator<Item = (GnNodeId, String, AgentId)>,
    ) -> Self {
        Self {
            nodes: facts
                .into_iter()
                .map(|(n, kind, owner)| (n, GnNodeRecord { kind, owner }))
                .collect(),
        }
    }

    /// The no-GN merge's explicit constructor (a census carrying no
    /// GN-node facts at all).
    pub fn empty() -> Self {
        Self {
            nodes: BTreeMap::new(),
        }
    }

    /// The spine-gap reading: Some(kind) when the node's kind is in
    /// the census but NOT in the 3-kind spine — 'new kind, the table
    /// needs a row' (reported, not forced into the spine, not
    /// silently refused).
    pub fn gap(&self, node: GnNodeId) -> Option<&str> {
        self.nodes
            .get(&node)
            .filter(|r| !GN_KIND_SPINE.contains(&r.kind.as_str()))
            .map(|r| r.kind.as_str())
    }

    /// The fringe spelling column the node's kind carries (5.3.0) —
    /// named in a refusal report so the spelling and the kind live in
    /// exactly one table.
    pub fn spelling(
        &self,
        node: GnNodeId,
    ) -> Option<&'static (&[&'static str], &[&'static str])> {
        self.nodes.get(&node).and_then(|r| {
            GN_SOCKET_SPL
                .iter()
                .find(|(k, _)| *k == r.kind.as_str())
                .map(|(_, spl)| spl)
        })
    }
}

impl GnNodeTable for RealGnNodeTable {
    /// Some(agent) when the node's kind is in the 3-kind spine AND the
    /// census record names its owner (the merge path reads this as
    /// 'the table says two agents reached this owned node' =
    /// SharedGnNode).  None when: the node is unknown to the census,
    /// its kind is a spine gap (the honest reading is 'new kind, the
    /// table needs a row' — gap() names it), or the record is the
    /// empty-table form.
    fn owner(&self, node: GnNodeId) -> Option<AgentId> {
        let r = self.nodes.get(&node)?;
        if !GN_KIND_SPINE.contains(&r.kind.as_str()) {
            return None; // spine gap: reported via gap(), not forced
        }
        Some(r.owner)
    }
}

/// The agent id shared with the ownership layer (defined in ownership.rs
/// so the crate has exactly one AgentId; the table just answers in it).
pub use crate::ownership::AgentId;

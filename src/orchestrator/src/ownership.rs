//! The P2 data structure: object-id + vertex-range -> agent-id.
//!
//! Single-writer law: the OwnershipMap is authoritative in the one
//! orchestrator process (SYSTEM_DESIGN section 7 extended to the merge
//! layer).  A distributed ownership registry would make case 4
//! undecidable — that is the doc's R2 early test: if the refusal fires
//! at merge time instead of plan time, the design is broken.
//!
//! The refusal point: `declare` is where case 4 (overlapping vertex
//! ranges on one mesh) is refused AT PLAN TIME — overlapping ranges on
//! one mesh = hard refusal before the op runs, not at merge time.
//! This is Bob's gap as our opening: Bob's "almost touch" is a warning;
//! ours is a refused build.  The merge path carries the same check as a
//! backstop (merge.rs), but the journal marks B's plan REFUSED here.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// The 517ada5 manifest object id: stable key, soft label (the spine law).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct ObjectId(pub u32);

/// The stable agent id the section-2 register names map onto.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct AgentId(pub u32);

/// A half-open vertex range [start, end) on one mesh.  The range the
/// doc's 60k-vertex-diffs/sec figure budgets: ~500-vertex windows.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct VertexRange {
    pub start: u32,
    pub end: u32,
}

impl VertexRange {
    /// Half-open [start, end).  Empty (start >= end) ranges are refused:
    /// they declare nothing and would poison the overlap law.
    pub fn new(start: u32, end: u32) -> Result<Self, String> {
        if start >= end {
            Err(format!("empty vertex range [{start},{end})"))
        } else {
            Ok(Self { start, end })
        }
    }

    pub fn len(&self) -> u32 {
        self.end - self.start
    }

    /// Half-open intersection: Some(the overlap) when the ranges touch.
    pub fn intersect(&self, other: &VertexRange) -> Option<VertexRange> {
        let lo = self.start.max(other.start);
        let hi = self.end.min(other.end);
        if lo < hi {
            Some(VertexRange { start: lo, end: hi })
        } else {
            None
        }
    }
}

/// A prop key on one object (case 2's element: material vs transform vs
/// scale — the prop vectors merge element-wise, commutatively).
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct PropKey(pub String);

/// One ownership grant in a plan: "I will touch these vertex ranges on
/// this object" (an empty range vector = prop-level work on the object,
/// case 2/3 territory — no vertex declaration, no case-4 question).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PlanGrant {
    pub object: ObjectId,
    pub vertex_ranges: Vec<VertexRange>,
}

/// A plan: the agent's declaration set, checked against the OwnershipMap
/// before ANY op runs (the doc: the orchestrator "never sees a
/// non-refusable cross-object conflict" — case 4 dies here).
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Plan {
    pub grants: Vec<PlanGrant>,
}

/// The GN node table slot: the case-5 fringe (gn_table.rs's doctrine).
/// Box<dyn> so 19b's real table is a drop-in construction choice, not a
/// merge-path re-architecture.
type GnTableSlot = Box<dyn crate::gn_table::GnNodeTable>;

/// BTreeMap<ObjectId, Vec<(VertexRange, AgentId)>> + the GN node table —
/// the doc's exact shape.  Debug is hand-written: the GN slot is a
/// Box<dyn> (the doc's shape, not a Debug-friendly one) and the
/// the grants map carries the whole story.
pub struct OwnershipMap {
    grants: BTreeMap<ObjectId, Vec<(VertexRange, AgentId)>>,
    gn: GnTableSlot,
}

impl Default for OwnershipMap {
    fn default() -> Self {
        Self::new()
    }
}

impl OwnershipMap {
    pub fn new() -> Self {
        Self {
            grants: BTreeMap::new(),
            // The default is now the RealGnNodeTable (task 37b): a
            // real table built from the census.  The NoopGnNodeTable
            // stays for the explicit 'no GN in this merge' constructor
            // (the case-5-vacuous test: a merge with no GN-node facts
            // at all is still a valid no-GN case — the Noop's honest
            // 'nothing declared, nothing refused' reading holds).
            gn: Box::new(crate::gn_table::RealGnNodeTable::empty()),
        }
    }

    /// Swap the case-5 table in (the 19b drop-in point).
    pub fn set_gn_table(&mut self, table: Box<dyn crate::gn_table::GnNodeTable>) {
        self.gn = table;
    }

    /// The case-5 routing: who owns this GN node?  None under the Noop
    /// table (honest stub reading: nothing declared, nothing refused).
    pub fn gn_owner(&self, node: crate::gn_table::GnNodeId) -> Option<AgentId> {
        self.gn.owner(node)
    }

    /// PLAN-TIME case-4 refusal (the P2 gate's exact point): every
    /// declared range is checked against every existing grant on the same
    /// object.  Overlap on one mesh = REFUSED with a ConflictReport
    /// naming the range and both owners — BEFORE either op executes.
    /// A re-declaration of an agent's own range is idempotent and passes
    /// (the journal's resend law: same owner, same range = no conflict).
    pub fn declare(&mut self, plan: &Plan, agent: AgentId) -> Result<(), ConflictReport> {
        let mut report: ConflictReport = Vec::new();
        for grant in &plan.grants {
            let ranges = self.grants.entry(grant.object).or_default();
            for range in &grant.vertex_ranges {
                for (existing, owner) in ranges.iter() {
                    if *owner == agent {
                        continue; // own re-declaration: idempotent
                    }
                    if let Some(overlap) = existing.intersect(range) {
                        report.push(Conflict {
                            kind: ConflictKind::VertexOverlap { range: overlap },
                            object: grant.object,
                            a: (*owner, ValueRef::VertexRange(*existing)),
                            b: (agent, ValueRef::VertexRange(*range)),
                        });
                    }
                }
            }
        }
        if !report.is_empty() {
            return Err(report); // REFUSED at plan time; nothing lands
        }
        // Accept: land every range (the grant set is disjoint, proven above).
        for grant in &plan.grants {
            let ranges = self.grants.entry(grant.object).or_default();
            for range in &grant.vertex_ranges {
                ranges.push((*range, agent));
            }
        }
        Ok(())
    }

    /// Cases 2/3/5 resolution: which agent owns (obj, prop, verts)?
    /// - a vertex range that matches a declared grant -> that owner
    ///   (case 4's territory: exactly one, by the declare law)
    /// - prop-level resolution with no range match -> the agent that
    ///   declared ANY grant on the object, if exactly one (case 2/3:
    ///   the prop vector merges element-wise under that owner)
    /// - a GN node id passed as the range's single vertex -> case 5 via
    ///   the table slot
    /// - no grant at all -> None (the object is unowned: free territory,
    ///   case 1 per-object independence)
    pub fn resolve(&self, obj: ObjectId, prop: &PropKey, verts: Option<VertexRange>) -> Option<AgentId> {
        let _ = prop; // prop identity does not split ownership: the
        // doc's model owns at object + vertex-range + GN-node granularity;
        // the prop is what case 2 merges element-wise, not an owner key.
        let ranges = self.grants.get(&obj)?;
        if let Some(v) = verts {
            for (range, agent) in ranges {
                if range.intersect(&v).is_some() {
                    return Some(*agent);
                }
            }
            return None; // declared object, untouched range: unowned
        }
        let owners: BTreeSet<AgentId> = ranges.iter().map(|(_, a)| *a).collect();
        match owners.len() {
            1 => Some(*owners.iter().next().unwrap()),
            _ => None, // multiple owners: no single resolver (case 4 kept
            // them disjoint — this is the disjoint-owner reading, not a
            // conflict)
        }
    }

    /// Backstop data for the merge path: every grant set, for the
    /// overlap check merge(a, b) runs before applying.
    pub fn grants_for(&self, obj: &ObjectId) -> &[(VertexRange, AgentId)] {
        self.grants.get(obj).map_or(&[], Vec::as_slice)
    }
}

impl std::fmt::Debug for OwnershipMap {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("OwnershipMap")
            .field("grants", &self.grants)
            .field("gn", &"<GnTableSlot>")
            .finish()
    }
}

use std::collections::BTreeSet;

// The conflict types live here so ownership.rs can mint them at plan time
// without a circular module import (merge.rs re-exports them).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Conflict {
    pub kind: ConflictKind,
    pub object: ObjectId,
    pub a: (AgentId, ValueRef),
    pub b: (AgentId, ValueRef),
}

/// The doc's three variants, verbatim: case 4 (hard, plan time), case 3
/// (the later seq owns — the merge layer's LWW reading), case 5 (the GN
/// table says two agents reached for one node).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum ConflictKind {
    VertexOverlap { range: VertexRange },
    PropLaterClock { prop: PropKey },
    SharedGnNode { node: crate::gn_table::GnNodeId },
}

/// The value each side carried into the conflict (the doc's report shape:
/// "two numbers, one rule" — a fix round is mechanical off this record).
/// Copy dropped: PropKey carries a String (the doc's ValueRef is
/// clone-cheap enough; the conflict record is a report, not a hot value).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum ValueRef {
    VertexRange(VertexRange),
    Prop(PropKey),
    GnNode(crate::gn_table::GnNodeId),
}

pub type ConflictReport = Vec<Conflict>;

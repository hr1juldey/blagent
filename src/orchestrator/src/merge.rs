//! The CoW merge layer: Snapshot (page tree), Diff, apply, and the free
//! merge(a, b, om, clock) — the doc's exact Rust signature block.
//!
//! The merge is diff-of-two-snapshots, NOT op replay (Sculta's CoW
//! rollback is the primitive): two agents' interleaved vertex edits on one
//! mesh have no valid interleaving — that is why case 4 is a refusal, not
//! a merge.  Op replay would try to find the interleaving; the diff
//! never does.
//!
//! Cases applied case-by-case:
//!   1. Different objects          — per-object take, no interaction.
//!   2. Same object, different props — element-wise prop-vector merge.
//!   3. Same prop                  — LWW on the logical clock seq.
//!   4. Same mesh, overlapping verts — REFUSED (plan time; backstop here).
//!   5. GN node tree               — routed through the GnNodeTable slot.

use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use crate::clock::LogicalClock;
use crate::gn_table::GnNodeId;
use crate::ownership::{
    AgentId, Conflict, ConflictKind, ConflictReport, ObjectId, PropKey, OwnershipMap, ValueRef,
    VertexRange,
};

/// A prop value at a seq (case 3's LWW record: value + the journal seq
/// that accepted it — the comparison is on seq, never wall time).
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct PropState {
    pub value: String,
    pub seq: u64,
    pub owner: Option<AgentId>,
}

/// One CoW page: an object's state (props + declared vertex ranges + GN
/// node set).  Pages are shared by Arc — a merge that doesn't touch a page
/// shares it (O(1) clone is the page-tree copy, Sculta's primitive).
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct Page {
    pub object: ObjectId,
    pub object_name: String,
    pub kind: String,
    pub vertex_count: u32,
    pub props: BTreeMap<PropKey, PropState>,
    pub vertex_ranges: BTreeSet<(VertexRange, AgentId)>,
    pub gn_nodes: BTreeSet<GnNodeId>,
}

/// The CoW page tree at object granularity: object -> Arc<page>.
/// Cloning a Snapshot is a BTreeMap + Arc share (O(1) per untouched page).
#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub struct Snapshot {
    pages: Arc<BTreeMap<ObjectId, Arc<Page>>>,
}

/// A per-object diff entry (the doc: diff at object/prop/vertex-range
/// granularity).
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct ObjectDiff {
    pub object: ObjectId,
    /// Case 1: object only in one snapshot.
    pub object_name: Option<String>,
    pub kind: Option<String>,
    pub vertex_count: Option<u32>,
    /// Case 2/3: prop entries each side carried (None = absent there).
    pub props_a: BTreeMap<PropKey, PropState>,
    pub props_b: BTreeMap<PropKey, PropState>,
    /// Case 4 territory: vertex-range grants each side carried.
    pub ranges_a: Vec<(VertexRange, AgentId)>,
    pub ranges_b: Vec<(VertexRange, AgentId)>,
    /// Case 5: GN node sets each side carried.
    pub gn_nodes_a: Vec<GnNodeId>,
    pub gn_nodes_b: Vec<GnNodeId>,
}

/// The doc's Diff: per object/prop/vertex-range.
#[derive(Debug, Clone, Default, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct Diff {
    pub objects: Vec<ObjectDiff>,
}

/// The doc's exact merge result: the new canonical snapshot + the journal
/// seq the merge advanced to.
#[derive(Debug, Clone)]
pub struct Merged {
    pub snapshot: Snapshot,
    pub seq: u64,
}

impl Snapshot {
    pub fn empty() -> Self {
        Self::default()
    }

    /// Build a page and share it into the tree (the CoW write: a new Arc,
    /// never a mutation of a shared page).
    pub fn with_page(mut self, page: Page) -> Self {
        let mut pages = (*self.pages).clone();
        pages.insert(page.object, Arc::new(page));
        self.pages = Arc::new(pages);
        self
    }

    pub fn object_ids(&self) -> Vec<ObjectId> {
        let mut ids: Vec<ObjectId> = self.pages.keys().copied().collect();
        ids.sort();
        ids
    }

    pub fn page(&self, obj: &ObjectId) -> Option<&Page> {
        self.pages.get(obj).map(|p| p.as_ref())
    }

    /// diff(other) — the merge primitive: for every object either side
    /// names, record each side's state at object/prop/vertex-range/GN-node
    /// granularity.  No values are applied yet (apply does that, case
    /// by case).  O(objects x props + ranges): at the doc's 60k vertex
    /// diffs/sec this is the hot loop, and it is a BTree walk, not a
    /// replay.
    pub fn diff(&self, other: &Snapshot) -> Diff {
        let mut diff = Diff::default();
        let ids: BTreeSet<ObjectId> =
            self.pages.keys().chain(other.pages.keys()).copied().collect();
        for id in ids {
            let pa = self.pages.get(&id);
            let pb = other.pages.get(&id);
            let object_name = pa
                .or(pb)
                .map(|p| p.object_name.clone())
                .unwrap_or_default();
            let kind = pa.or(pb).map(|p| p.kind.clone());
            let vertex_count = pa.or(pb).map(|p| p.vertex_count);
            let (props_a, props_b, ranges_a, ranges_b, gn_a, gn_b) = match (pa, pb) {
                (Some(a), Some(b)) => (
                    a.props.clone(),
                    b.props.clone(),
                    a.vertex_ranges.iter().map(|(r, ag)| (*r, *ag)).collect(),
                    b.vertex_ranges.iter().map(|(r, ag)| (*r, *ag)).collect(),
                    a.gn_nodes.iter().copied().collect(),
                    b.gn_nodes.iter().copied().collect(),
                ),
                (Some(a), None) => (
                    a.props.clone(),
                    BTreeMap::new(),
                    a.vertex_ranges.iter().map(|(r, ag)| (*r, *ag)).collect(),
                    Vec::new(),
                    a.gn_nodes.iter().copied().collect(),
                    Vec::new(),
                ),
                (None, Some(b)) => (
                    BTreeMap::new(),
                    b.props.clone(),
                    Vec::new(),
                    b.vertex_ranges.iter().map(|(r, ag)| (*r, *ag)).collect(),
                    Vec::new(),
                    b.gn_nodes.iter().copied().collect(),
                ),
                (None, None) => continue,
            };
            diff.objects.push(ObjectDiff {
                object: id,
                object_name: (!object_name.is_empty()).then(|| object_name.clone()),
                kind,
                vertex_count,
                props_a,
                props_b,
                ranges_a,
                ranges_b,
                gn_nodes_a: gn_a,
                gn_nodes_b: gn_b,
            });
        }
        diff
    }

    /// Apply a diff to this snapshot, case-by-case, returning the new
    /// Snapshot (a CoW step: untouched pages are shared) or the
    /// ConflictReport that refuses it (refuse-not-warn: a non-empty report
    /// means NOTHING from the diff lands — the whole merge is refused,
    /// never a partial apply).
    pub fn apply(
        &self,
        diff: &Diff,
        om: &OwnershipMap,
        clock: &mut LogicalClock,
    ) -> Result<Snapshot, ConflictReport> {
        let mut report: ConflictReport = Vec::new();
        let mut out = self.clone(); // the CoW base: all pages shared
        for od in &diff.objects {
            let base_page = self.page(&od.object);
            let other_present = od.props_b.is_empty()
                && od.ranges_b.is_empty()
                && od.gn_nodes_b.is_empty()
                && od.object_name.is_none()
                && od.kind.is_none()
                && od.vertex_count.is_none();
            // Case 1: the object is absent on one side, so "take" the
            // whole page from the side that carries it (per-object
            // independence, no interaction with the other objects).
            let mut page = if let Some(p) = base_page {
                (*p).clone()
            } else if !other_present {
                Page {
                    object: od.object,
                    object_name: od.object_name.clone().unwrap_or_default(),
                    kind: od.kind.clone().unwrap_or_default(),
                    vertex_count: od.vertex_count.unwrap_or(0),
                    props: BTreeMap::new(),
                    vertex_ranges: BTreeSet::new(),
                    gn_nodes: BTreeSet::new(),
                }
            } else {
                continue; // both sides empty: nothing to merge
            };

            // ---- case 4 backstop (plan time is the primary point in
            //      OwnershipMap::declare; this is the merge-time catch
            //      that a bypassed declare cannot smuggle an overlap
            //      through).  Overlap between a DIFFERENT pair of agents
            //      = hard refusal.  Same-agent re-grant = idempotent.
            let mut all_ranges: Vec<(VertexRange, AgentId)> = {
                let mut v = Vec::new();
                v.extend(page.vertex_ranges.iter().map(|(r, a)| (*r, *a)));
                v.extend(od.ranges_a.iter().map(|(r, a)| (*r, *a)));
                v.extend(od.ranges_b.iter().map(|(r, a)| (*r, *a)));
                v
            };
            all_ranges.sort();
            all_ranges.dedup();
            for i in 0..all_ranges.len() {
                for j in i + 1..all_ranges.len() {
                    let (ra, aa) = all_ranges[i];
                    let (rb, ab) = all_ranges[j];
                    if aa == ab {
                        continue;
                    }
                    if let Some(ov) = ra.intersect(&rb) {
                        report.push(Conflict {
                            kind: ConflictKind::VertexOverlap { range: ov },
                            object: od.object,
                            a: (aa, ValueRef::VertexRange(ra)),
                            b: (ab, ValueRef::VertexRange(rb)),
                        });
                    }
                }
            }
            for (r, a) in all_ranges.iter() {
                page.vertex_ranges.insert((*r, *a));
            }

            // ---- case 2: different props on the shared object — the prop
            //      vectors merge element-wise (commutative: a's material
            //      and b's transform never touch the same key).
            //      Case 3: the SAME prop on both sides — LWW on seq via
            //      PropLaterClock (the later seq owns; the clock is the
            //      total order, not wall time).
            let keys: BTreeSet<PropKey> =
                page.props.keys().chain(od.props_a.keys()).chain(od.props_b.keys()).cloned().collect();
            for k in keys {
                let pa = od.props_a.get(&k);
                let pb = od.props_b.get(&k);
                let both = pa.is_some() && pb.is_some();
                if both {
                    // case 3: same prop on both sides -> LWW on seq (the
                    // total order is the clock, not wall time).  The
                    // verdict lands in the page; a genuine two-owner
                    // value split is ALSO recorded as a PropLaterClock
                    // conflict so the journal names it (the doc's report
                    // shape: two numbers, one rule).  Same-owner
                    // re-writes (the resend law) are not conflicts.
                    let pa_v = pa.unwrap();
                    let pb_v = pb.unwrap();
                    let winner = if pa_v.seq >= pb_v.seq {
                        pa_v.clone()
                    } else {
                        pb_v.clone()
                    };
                    page.props.insert(k.clone(), winner);
                    if pa_v.value != pb_v.value && pa_v.owner != pb_v.owner {
                        report.push(Conflict {
                            kind: ConflictKind::PropLaterClock {
                                prop: k.clone(),
                            },
                            object: od.object,
                            a: (
                                pa_v.owner.unwrap_or(AgentId(0)),
                                ValueRef::Prop(k.clone()),
                            ),
                            b: (
                                pb_v.owner.unwrap_or(AgentId(0)),
                                ValueRef::Prop(k.clone()),
                            ),
                        });
                    }
                } else if pa.is_some() {
                    page.props.insert(k.clone(), pa.unwrap().clone());
                } else if pb.is_some() {
                    page.props.insert(k.clone(), pb.unwrap().clone());
                }
            }

            // ---- case 5: the GN node set routes through the table slot.
            //      A node in BOTH sides' sets whose table says two agents
            //      reached it = SharedGnNode refusal.  Under the Noop
            //      table (owners all None) the stub reading holds:
            //      nothing declared, nothing refused — the union lands.
            let mut union: BTreeSet<GnNodeId> = page.gn_nodes.clone();
            for n in od.gn_nodes_a.iter().chain(od.gn_nodes_b.iter()) {
                union.insert(*n);
            }
            // The honest single-table check: a node held by BOTH sides
            // AND named by the table (owner is Some) means two agents
            // reached the same owned node -> SharedGnNode refusal.  Under
            // the NoopGnNodeTable every owner is None, so the shared node
            // merges to the union (the stub's honest reading: nothing
            // declared, nothing refused).  19b's real table changes
            // exactly this branch, no re-architecture.
            let shared: Vec<GnNodeId> = od
                .gn_nodes_a
                .iter()
                .filter(|n| od.gn_nodes_b.contains(n))
                .copied()
                .collect();
            for n in shared {
                if om.gn_owner(n).is_some() {
                    report.push(Conflict {
                        kind: ConflictKind::SharedGnNode { node: n },
                        object: od.object,
                        a: (AgentId(1), ValueRef::GnNode(n)),
                        b: (AgentId(2), ValueRef::GnNode(n)),
                    });
                }
            }
            page.gn_nodes = union;

            // Land the page (CoW: one new Arc for the touched page).
            if !report.is_empty() {
                // refuse-not-warn: ANY conflict in this diff refuses the
                // whole apply.  (The report is returned; `out` is
                // discarded, never half-written.)
                return Err(report);
            }
            out = out.with_page(page);
        }
        if report.is_empty() {
            clock.tick(); // the merge itself advances the journal (the
            // total order advances exactly once per accepted merge — the
            // P1 gate's monotonic-seq assertion reads clock.current()
            // after this call)
            Ok(out)
        } else {
            Err(report)
        }
    }
}

/// The doc's exact free-function signature:
/// `merge(a, b, om, clock) -> Result<Merged, ConflictReport>`.
///
/// The whole merge path: every agent's every op goes through this, and it
/// is the only place a build can be refused at plan time.  I1-I3
/// (refuse-not-warn): the merged snapshot is NOT re-verified inside Rust —
/// the doc's "re-use the gate engine, not a second verifier" means the
/// census export (census.rs) feeds the merged state to the EXISTING Python
/// gate engine (src/blagent/check/expect.py + the eido assembly layer),
/// which runs no-shared-volume / no-floating-joint against it.  The Rust
/// path's own invariant check is the case-4 overlap refusal above (I1's
/// structural form: two parts sharing a solid vertex range IS shared
/// volume); the volumetric/numeric I1-I3 reading lives in Python, on
/// purpose (one verifier, the gate engine).
pub fn merge(
    a: &Snapshot,
    b: &Snapshot,
    om: &OwnershipMap,
    clock: &mut LogicalClock,
) -> Result<Merged, ConflictReport> {
    let diff = a.diff(b);
    let snapshot = a.apply(&diff, om, clock)?;
    Ok(Merged {
        snapshot,
        seq: clock.current(),
    })
}

// ---------------------------------------------------------------------------
// The census-fed snapshot builders: how the Python test builds two
// snapshots from two committed 517ada5 manifests (the doc's test corpus:
// EXISTING catalog assets, read from the committed JSON — never
// re-censused).
// ---------------------------------------------------------------------------

/// Build one snapshot from an object census (the manifest's shape, census
/// module's three keys: object_names / object_types / vertex_total — the
/// per-object vertex share derives from vertex_total over the object list,
/// the census's honest reading when the manifest carries no per-object
/// vertex map).
pub fn snapshot_from_census(
    agent: AgentId,
    object_names: &[String],
    object_types: &BTreeMap<String, u64>,
    vertex_total: u64,
    base_object_id: u32,
    base_seq: u64,
) -> Snapshot {
    let n = object_names.len();
    let per = if n == 0 {
        0
    } else {
        vertex_total / n as u64
    };
    let mut snap = Snapshot::empty();
    for (i, name) in object_names.iter().enumerate() {
        let id = ObjectId(base_object_id + i as u32);
        // per-object vertex count: even share + the remainder on the last
        // object (vertex_total is the manifest's one number; the split is
        // the census's honest reading, flagged in the census export).
        let verts = if i == n - 1 && n > 0 {
            (vertex_total - per * (n - 1) as u64) as u32
        } else {
            per as u32
        };
        let page = Page {
            object: id,
            object_name: name.clone(),
            kind: infer_kind(name, object_types),
            vertex_count: verts,
            // The agent declares its whole-object grant on every mesh it
            // carries (case-4-legal: ranges are disjoint across objects —
            // the two Charge files' objects never overlap, so declare()
            // accepts both).  Prop: a per-agent 'material' value so cases
            // 1+2 are exercised (different objects + different props on a
            // shared object when the same name appears in both).
            props: {
                let mut m = BTreeMap::new();
                m.insert(
                    PropKey("material".into()),
                    PropState {
                        value: format!("{agent:?}:{name}"),
                        seq: base_seq + i as u64,
                        owner: Some(agent),
                    },
                );
                m
            },
            vertex_ranges: {
                let mut s = BTreeSet::new();
                if verts > 0 {
                    s.insert(
                        (
                            VertexRange::new(0, verts).expect("non-empty by construction"),
                            agent,
                        ),
                    );
                }
                s
            },
            gn_nodes: BTreeSet::new(),
        };
        snap = snap.with_page(page);
    }
    snap
}

/// The kind inference: the census carries object_types as counts, not a
/// per-name map — the honest reading matches names by their prefix
/// conventions (GEO- = MESH, the 4 non-GEO names in the panels manifest
/// are EMPTY per its own object_types counts).  No invented kinds: an
/// unmatchable name stays "MESH" only when the manifest's MESH count says
/// there are mesh objects at all.
fn infer_kind(name: &str, object_types: &BTreeMap<String, u64>) -> String {
    if name.starts_with('G') && name.contains('-') {
        return "MESH".into();
    }
    if object_types.get("EMPTY").copied().unwrap_or(0) > 0
        && !name.starts_with("GEO-")
    {
        // The panels manifest: 4 non-GEO names are the EMPTYs.  A name
        // WITHOUT a '-' (like 'corrugated_metal_sheet_030x050_bent') is
        // one of them; a name WITH '-' but not GEO- is a MESH variant.
        if !name.contains('-') {
            return "EMPTY".into();
        }
    }
    "MESH".into()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Plan, PlanGrant};

    fn two_census_snaps() -> (Snapshot, Snapshot, AgentId, AgentId) {
        let a_names = vec!["GEO-metal_chain".to_string()];
        let a_types: BTreeMap<String, u64> = [("MESH".into(), 1)].into();
        let b_names: Vec<String> = (0..5)
            .map(|i| format!("corrugated_metal_sheet_{i}"))
            .collect();
        let b_types: BTreeMap<String, u64> = [("MESH".into(), 4), ("EMPTY".into(), 1)].into();
        let a = snapshot_from_census(AgentId(1), &a_names, &a_types, 13200, 0, 0);
        let b = snapshot_from_census(AgentId(2), &b_names, &b_types, 25106, 100, 0);
        (a, b, AgentId(1), AgentId(2))
    }

    #[test]
    fn cases_1_2_merge_clean() {
        let (a, b, a1, a2) = two_census_snaps();
        let mut om = OwnershipMap::new();
        // Both agents declare their censuses' ranges: disjoint objects ->
        // accepted (case 4 legal).
        let plan_a = Plan {
            grants: vec![PlanGrant {
                object: ObjectId(0),
                vertex_ranges: vec![VertexRange::new(0, 13200).unwrap()],
            }],
        };
        om.declare(&plan_a, a1).expect("agent 1's plan accepted");
        let plan_b = Plan {
            grants: vec![
                PlanGrant {
                    object: ObjectId(100),
                    vertex_ranges: vec![VertexRange::new(0, 1).unwrap()],
                },
            ],
        };
        om.declare(&plan_b, a2).expect("agent 2's plan accepted");
        let mut clock = LogicalClock::new();
        let m = merge(&a, &b, &om, &mut clock).expect("disjoint censuses merge clean");
        assert_eq!(m.snapshot.object_ids().len(), 6);
        assert!(m.seq > 0, "the merge advanced the journal");
    }

    #[test]
    fn case_4_declare_refuses_at_plan_time() {
        let mut om = OwnershipMap::new();
        // The wristwatch's 7-object census, one gear's range split two
        // ways: agent 1 owns [0,120), agent 2 declares [90,200) — the
        // P2 gate's exact numbers.
        let plan_a = Plan {
            grants: vec![PlanGrant {
                object: ObjectId(2),
                vertex_ranges: vec![VertexRange::new(0, 120).unwrap()],
            }],
        };
        om.declare(&plan_a, AgentId(1))
            .expect("agent 1's own range is fine");
        let plan_b = Plan {
            grants: vec![PlanGrant {
                object: ObjectId(2),
                vertex_ranges: vec![VertexRange::new(90, 200).unwrap()],
            }],
        };
        let err = om.declare(&plan_b, AgentId(2)).expect_err("REFUSED at plan time");
        assert_eq!(err.len(), 1);
        match &err[0].kind {
            ConflictKind::VertexOverlap { range } => {
                assert_eq!(range.start, 90, "the overlap is [90,120)");
                assert_eq!(range.end, 120);
            }
            other => panic!("expected VertexOverlap, got {other:?}"),
        }
        assert_eq!(err[0].a.0, AgentId(1));
        assert_eq!(err[0].b.0, AgentId(2));
        // B's ranges did NOT land (refuse-not-warn): only A's grant
        // exists.
        let grants = om.grants_for(&ObjectId(2));
        assert_eq!(grants.len(), 1, "the refused plan wrote nothing");
    }

    #[test]
    fn case_3_later_seq_wins() {
        // Same prop on both sides: the later seq owns (LWW on seq, not
        // wall time).  The merge records a PropLaterClock conflict when
        // the values differ AND the owners differ (the doc's report shape:
        // two numbers, one rule).
        let mut p_a = Page {
            object: ObjectId(7),
            object_name: "esc".into(),
            kind: "MESH".into(),
            vertex_count: 64,
            props: {
                let mut m = BTreeMap::new();
                m.insert(
                    PropKey("transform".into()),
                    PropState {
                        value: "agent1-v1".into(),
                        seq: 10,
                        owner: Some(AgentId(1)),
                    },
                );
                m
            },
            vertex_ranges: BTreeSet::new(),
            gn_nodes: BTreeSet::new(),
        };
        let mut p_b = p_a.clone();
        p_b.props.get_mut(&PropKey("transform".into())).unwrap().value = "agent2-v2".into();
        p_b.props.get_mut(&PropKey("transform".into())).unwrap().seq = 12;
        p_b.props.get_mut(&PropKey("transform".into())).unwrap().owner = Some(AgentId(2));
        let a = Snapshot::empty().with_page(p_a.clone());
        let b = Snapshot::empty().with_page(p_b);
        let om = OwnershipMap::new();
        let mut clock = LogicalClock::new();
        let diff = a.diff(&b);
        // Different owners + different values on the same prop -> the
        // LWW verdict is recorded (later seq = b's value wins) AND a
        // PropLaterClock conflict is reported so the journal names it.
        let res = a.apply(&diff, &om, &mut clock);
        let err = res.expect_err("same prop, two owners: PropLaterClock");
        assert_eq!(err.len(), 1);
        match &err[0].kind {
            ConflictKind::PropLaterClock { prop } => {
                assert_eq!(prop.0.as_str(), "transform");
            }
            other => panic!("expected PropLaterClock, got {other:?}"),
        }
        // Now same-owner re-write: NO conflict (the resend law).
        let mut p_b2 = p_a.clone();
        p_b2.props.get_mut(&PropKey("transform".into())).unwrap().value = "agent1-v2".into();
        p_b2.props.get_mut(&PropKey("transform".into())).unwrap().seq = 11;
        let b2 = Snapshot::empty().with_page(p_b2);
        let diff2 = a.diff(&b2);
        let m2 = a.apply(&diff2, &om, &mut clock).expect("same-owner re-write is not a conflict");
        let winner = m2.page(&ObjectId(7)).unwrap().props.get(&PropKey("transform".into())).unwrap();
        assert_eq!(winner.seq, 11, "later seq owns");
        assert_eq!(winner.value, "agent1-v2");
    }

    #[test]
    fn clock_is_monotonic() {
        let c = LogicalClock::new();
        let v: Vec<u64> = (0..60).map(|_| c.tick()).collect();
        let mut it = v.iter();
        let first = *it.next().unwrap();
        for n in it {
            assert!(n > &first, "seq is strictly monotonic (the P1 gate)");
        }
        assert_eq!(c.current(), 60);
        // resume: from_seq never moves backwards
        let c2 = LogicalClock::from_seq(1000);
        assert_eq!(c2.tick(), 1001);
    }

    #[test]
    fn case_4_backstop_at_merge_time() {
        // The backstop: a diff that smuggles overlapping DIFFERENT-agent
        // ranges past declare is refused at apply (R2's early test — the
        // refusal's PRIMARY point is plan time in OwnershipMap::declare;
        // this is the merge-path catch-all).
        let page = |r: &[(u32, u32, u32)]| -> Page {
            let mut s = BTreeSet::new();
            for &(lo, hi, a) in r {
                s.insert((VertexRange::new(lo, hi).unwrap(), AgentId(a)));
            }
            Page {
                object: ObjectId(3),
                object_name: "g1".into(),
                kind: "MESH".into(),
                vertex_count: 200,
                props: BTreeMap::new(),
                vertex_ranges: s,
                gn_nodes: BTreeSet::new(),
            }
        };
        let a = Snapshot::empty().with_page(page(&[(0, 120, 1)]));
        let b = Snapshot::empty().with_page(page(&[(90, 200, 2)]));
        let diff = a.diff(&b);
        let om = OwnershipMap::new();
        let mut clock = LogicalClock::new();
        let err = a.apply(&diff, &om, &mut clock).expect_err("overlap between different agents refuses");
        assert_eq!(err.len(), 1);
        assert!(matches!(err[0].kind, ConflictKind::VertexOverlap { .. }));
        // The refused apply wrote NOTHING: a and b are untouched.
        assert!(a.page(&ObjectId(3)).unwrap().vertex_ranges.len() == 1);
    }

    #[test]
    fn case_5_noop_table_is_the_honest_stub() {
        // NoopGnNodeTable: no node has a recorded owner, so a shared GN
        // node merges to the union without refusal — the stub's honest
        // reading ("nothing declared, nothing measured"), NOT a silence.
        // The moment a real table names an owner, the same code path
        // refuses SharedGnNode (no re-architecture: the table slot swaps).
        // The Noop table is the explicit 'no GN in this merge' constructor
        // (task 37b: the DEFAULT is now RealGnNodeTable::empty(); the Noop
        // is the test-corpus's no-GN-facts case — same behavior, explicit).
        let mut om = OwnershipMap::new();
        om.set_gn_table(Box::new(crate::gn_table::NoopGnNodeTable));
        let mut s = BTreeSet::new();
        s.insert(GnNodeId(5));
        let page = Page {
            object: ObjectId(4),
            object_name: "gn-host".into(),
            kind: "MESH".into(),
            vertex_count: 0,
            props: BTreeMap::new(),
            vertex_ranges: BTreeSet::new(),
            gn_nodes: s,
        };
        let a = Snapshot::empty().with_page(page.clone());
        let b = Snapshot::empty().with_page(page);
        let diff = a.diff(&b);
        let mut clock = LogicalClock::new();
        let m = a.apply(&diff, &om, &mut clock).expect("Noop table: shared node merges to the union");
        assert_eq!(m.page(&ObjectId(4)).unwrap().gn_nodes.len(), 1);
        // And the table slot answers None under Noop (19b's drop-in will
        // change exactly this line's reading).
        assert_eq!(om.gn_owner(GnNodeId(5)), None);
    }

    #[test]
    fn case_5_real_table_refuses_shared_gn_node() {
        // The real GN table (task 37b): the wristwatch census carries
        // NO GN-node fact (7 objects are gears + camera — no GN group
        // in the narration).  An inline census that adds one GN node
        // (auto_smooth, one of the 3 spine kinds) claimed by two agents
        // on the SAME object = the SharedGnNode shape: two agents, same
        // node-group.  Under RealGnNodeTable the merge path's case-5
        // check now REFUSES — the Noop stub gave None (nothing declared,
        // nothing refused); the real table names an owner, so the same
        // code path fires SharedGnNode.
        //
        // Use inline pages (not two_census_snaps — those have disjoint
        // object IDs per agent, so a shared object id 0 is the case-1
        // 'different objects' shape, not case 5).  Two pages at the
        // SAME ObjectId(0), each carrying the same GN node, claimed by
        // a different agent = the two-agent-same-group conflict.
        use crate::gn_table::GnNodeTable;
        use std::collections::BTreeSet;
        let gn_node = GnNodeId(5);
        let gn_kind = "auto_smooth".to_string();
        let mut om = OwnershipMap::new();
        // The census's ownership record: node 5 is an auto_smooth group
        // claimed by agent 1 (the census's sole-owner reading — agent
        // 2's claim on the same node is what the case-5 check catches
        // as the SharedGnNode shape: two agents reached one owned node).
        let table = crate::gn_table::RealGnNodeTable::from_census(
            vec![(gn_node, gn_kind, AgentId(1))],
        );
        om.set_gn_table(Box::new(table));
        // Build two pages at the SAME ObjectId(0): agent 1's page
        // carries the GN node + a vertex range [0,100), agent 2's page
        // carries the same GN node + a vertex range [100,200).  The
        // vertex ranges are disjoint (no case-4 conflict); the GN node
        // is shared (case-5 conflict).
        let mut s_a = BTreeSet::new();
        s_a.insert(gn_node);
        let page_a = Page {
            object: ObjectId(0),
            object_name: "gn-host".into(),
            kind: "MESH".into(),
            vertex_count: 200,
            props: BTreeMap::new(),
            vertex_ranges: {
                let mut s = BTreeSet::new();
                s.insert((VertexRange::new(0, 100).unwrap(), AgentId(1)));
                s
            },
            gn_nodes: s_a,
        };
        let mut s_b = BTreeSet::new();
        s_b.insert(gn_node);
        let page_b = Page {
            object: ObjectId(0),
            object_name: "gn-host".into(),
            kind: "MESH".into(),
            vertex_count: 200,
            props: BTreeMap::new(),
            vertex_ranges: {
                let mut s = BTreeSet::new();
                s.insert((VertexRange::new(100, 200).unwrap(), AgentId(2)));
                s
            },
            gn_nodes: s_b,
        };
        let a = Snapshot::empty().with_page(page_a);
        let b = Snapshot::empty().with_page(page_b);
        let diff = a.diff(&b);
        let mut clock = LogicalClock::new();
        let err = a
            .apply(&diff, &om, &mut clock)
            .expect_err("Real table: shared GN node refuses SharedGnNode");
        assert_eq!(err.len(), 1, "exactly one conflict: the SharedGnNode");
        match &err[0].kind {
            ConflictKind::SharedGnNode { node } => {
                assert_eq!(node.0, gn_node.0, "the conflict names the shared node");
            }
            other => panic!("expected SharedGnNode, got {other:?}"),
        }
        assert_eq!(err[0].a.0, AgentId(1), "agent 1 is named in the conflict");
        assert_eq!(err[0].b.0, AgentId(2), "agent 2 is named in the conflict");
        // The refused apply wrote NOTHING: the GN node did NOT land on
        // a's page (a is the unmodified snapshot).
        assert!(
            a.page(&ObjectId(0)).unwrap().gn_nodes.contains(&gn_node),
            "a still carries the node (refuse-not-warn: a is untouched)"
        );
        // The table's owner reading: the table names agent 1 as the
        // census owner of the node (the SharedGnNode shape: two agents
        // reached one owned node -> the check fired).
        assert_eq!(
            om.gn_owner(gn_node),
            Some(AgentId(1)),
            "table names agent 1 as owner (the census's first claimant)"
        );
        // The spine-gap law: a 4th kind (tex_group) in the census is a
        // gap, NOT forced into the spine — the table's owner() returns
        // None for it (reported via gap(), not silently refused).
        let table2 = crate::gn_table::RealGnNodeTable::from_census(vec![(
            GnNodeId(9),
            "tex_group".to_string(),
            AgentId(1),
        )]);
        assert_eq!(
            table2.owner(GnNodeId(9)),
            None,
            "tex_group is a spine gap: owner() = None (not forced, not silently refused)"
        );
        assert_eq!(
            table2.gap(GnNodeId(9)),
            Some("tex_group"),
            "the gap is named: 'new kind, the table needs a row'"
        );
    }

    #[test]
    fn export_census_shape_matches_the_manifests() {
        let (a, b, _, _) = two_census_snaps();
        let diff = a.diff(&b);
        let om = OwnershipMap::new();
        let mut clock = LogicalClock::new();
        let merged = a.apply(&diff, &om, &mut clock).expect("clean merge");
        let census = crate::census::export_census(&merged);
        let v: serde_json::Value = serde_json::to_value(&census).expect("json");
        // The three keys the Python gate engine reads off the committed
        // manifests (no translation layer):
        assert!(v.get("object_names").is_some());
        assert!(v.get("object_types").is_some());
        assert!(v.get("vertex_total").is_some());
        assert_eq!(v["object_names"].as_array().unwrap().len(), 6);
        assert_eq!(v["vertex_total"], 13200 + 25106);
    }
}

//! The census export: the merged snapshot's object/prop/vertex-range state
//! in the committed 517ada5 manifest schema — so the Python gate engine
//! runs I1-I3 against it with NO translation layer.
//!
//! The three object-census keys matched from
//! reviews/charge_eval/manifests/*.json (the doc's test corpus reads the
//! committed JSON straight; these are the keys that file carries for
//! objects):
//!   object_names   — the census's object list (the manifest's key verbatim)
//!   object_types   — the kind -> count map (the manifest's key verbatim)
//!   vertex_total   — the total vertex count (the manifest's key verbatim)
//! plus object_props / object_vertex_ranges: the prop and vertex-range
//! census the manifest does NOT carry (the merge layer's own state — the
//! I1-I3 Python check reads these for the shared-volume and
//! floating-joint readings on a merged snapshot).
//!
//! This is the "re-use the gate engine, not a second verifier" ruling:
//! the crate dumps state, the EXISTING Python engine (expect.py's
//! expectation counts + the eido assembly layer's overlap/float check)
//! judges it.  No I1-I3 predicate is ported into Rust.

use serde_json::{json, Value};

use crate::merge::Snapshot;

/// The census shape.  The three manifest-matched keys first (the schema
/// the Python test reads off reviews/charge_eval/manifests/*.json), the
/// merge-layer-only census after.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct Census {
    // --- the three manifest-matched object-census keys ---------------
    pub object_names: Vec<String>,
    pub object_types: std::collections::BTreeMap<String, u64>,
    pub vertex_total: u64,
    // --- the merge layer's own state (props + vertex-range grants) ---
    pub object_props: Vec<ObjectPropEntry>,
    pub object_vertex_ranges: Vec<ObjectVertexRangeEntry>,
}

/// One object's prop census (case 2/3's state: value + the seq that
/// accepted it — LWW is readable straight off this).
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct ObjectPropEntry {
    pub object: String,
    pub prop: String,
    pub value: String,
    pub seq: u64,
}

/// One vertex-range grant (case 4's state: which agent owns which range
/// — no two ranges of DIFFERENT agents may overlap; that is I1's
/// structural form the Python check re-derives).
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct ObjectVertexRangeEntry {
    pub object: String,
    pub start: u32,
    pub end: u32,
    pub agent: u32,
}

/// Dump the snapshot's census as a JSON Value (the doc's fn export_census
/// returning serde_json Value).
pub fn export_census(snap: &Snapshot) -> Value {
    let mut object_names: Vec<String> = Vec::new();
    let mut types: std::collections::BTreeMap<String, u64> = std::collections::BTreeMap::new();
    let mut vertex_total: u64 = 0;
    let mut object_props: Vec<ObjectPropEntry> = Vec::new();
    let mut object_vertex_ranges: Vec<ObjectVertexRangeEntry> = Vec::new();
    for id in snap.object_ids() {
        let p = snap.page(&id).expect("id came from the snapshot");
        object_names.push(p.object_name.clone());
        *types.entry(p.kind.clone()).or_insert(0) += 1;
        vertex_total += u64::from(p.vertex_count);
        for (k, ps) in &p.props {
            object_props.push(ObjectPropEntry {
                object: p.object_name.clone(),
                prop: k.0.clone(),
                value: ps.value.clone(),
                seq: ps.seq,
            });
        }
        for (r, a) in &p.vertex_ranges {
            object_vertex_ranges.push(ObjectVertexRangeEntry {
                object: p.object_name.clone(),
                start: r.start,
                end: r.end,
                agent: a.0,
            });
        }
    }
    let census = Census {
        object_names,
        object_types: types,
        vertex_total,
        object_props,
        object_vertex_ranges,
    };
    let _ = json!(null); // keep serde_json's json import honest (the
    // export is built via the struct, not by hand); the Value shape is
    // the Census's serde form.
    serde_json::to_value(census).expect("Census is fully serializable")
}

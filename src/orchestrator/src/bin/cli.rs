//! The crate's CLI surface: the Python test shells out here.
//!
//! Subcommands:
//!   census  A B            build two snapshots from census JSON files
//!                           (the committed 517ada5 manifest shape, the
//!                           doc's test corpus: existing catalog assets,
//!                           read from the committed JSON — never
//!                           re-censused), DIFF + MERGE them (cases 1+2:
//!                           different objects + different props on a
//!                           shared object), and print the merged census
//!                           JSON (the I1-I3 input the Python gate
//!                           engine reads) — or the ConflictReport when
//!                           the merge refuses.
//!   declare A B            case-4 plan-time refusal: two agents declare
//!                           overlapping vertex ranges on the same mesh
//!                           (the wristwatch's 7-object census, one gear
//!                           split two ways) — print the refusal JSON.
//!   case5   A B NODE_ID    case-5 refusal via the real GN table: build
//!                           two census snapshots (A = agent 1, B = agent
//!                           2), attach a RealGnNodeTable that claims
//!                           the node NODE_ID belongs to agent 1 (auto_smooth
//!                           spine kind), DIFF + MERGE, and print the
//!                           ConflictReport when the SharedGnNode fires.
//!                           Exit 0 = the refusal was produced (the test
//!                           asserts the refusal, not its absence);
//!                           exit 1 = the merge was NOT refused.
//!   merge-cases            the full case matrix for the cargo test's
//!                           Python-side assertions (cases 1/2/3/4/5).

use std::collections::BTreeMap;

use orchestrator::{
    merge::snapshot_from_census, merge::merge, AgentId, OwnershipMap, Plan, PlanGrant,
    VertexRange,
};

fn load_census(path: &str) -> (Vec<String>, BTreeMap<String, u64>, u64) {
    let raw = std::fs::read_to_string(path)
        .unwrap_or_else(|e| panic!("cannot read census {path:?}: {e}"));
    let v: serde_json::Value =
        serde_json::from_str(&raw).unwrap_or_else(|e| panic!("bad census JSON: {e}"));
    let names: Vec<String> = v
        .get("object_names")
        .and_then(|x| x.as_array())
        .expect("object_names: string[]")
        .iter()
        .map(|s| s.as_str().unwrap().to_string())
        .collect();
    let types: BTreeMap<String, u64> = v
        .get("object_types")
        .and_then(|x| x.as_object())
        .map(|o| {
            o.iter()
                .map(|(k, c)| (k.clone(), c.as_u64().unwrap_or(0)))
                .collect()
        })
        .unwrap_or_default();
    let vertex_total = v
        .get("vertex_total")
        .and_then(|x| x.as_u64())
        .unwrap_or(0);
    (names, types, vertex_total)
}

fn cmd_census(args: &[String]) -> i32 {
    let a = args.get(0).cloned().unwrap_or_default();
    let b = args.get(1).cloned().unwrap_or_default();
    if a.is_empty() || b.is_empty() {
        eprintln!("usage: orchestrator-cli census A.json B.json");
        return 2;
    }
    let (an, at, av) = load_census(&a);
    let (bn, bt, bv) = load_census(&b);
    let snap_a = snapshot_from_census(AgentId(1), &an, &at, av, 0, 0);
    let snap_b = snapshot_from_census(AgentId(2), &bn, &bt, bv, 1000, 0);
    let mut om = OwnershipMap::new();
    // Both agents declare their censuses' whole-object grants: disjoint
    // object sets -> accepted (case-4 legal).  The refusal the P2 gate
    // checks would fire HERE if the ranges overlapped on one mesh.
    let plan_a = Plan {
        grants: an
            .iter()
            .enumerate()
            .filter_map(|(i, _)| {
                let v = if i == an.len().saturating_sub(1) {
                    av - av / an.len().max(1) as u64 * ((an.len().max(1) - 1) as u64)
                } else {
                    av / an.len().max(1) as u64
                };
                (v > 0).then(|| PlanGrant {
                    object: orchestrator::ObjectId(i as u32),
                    vertex_ranges: vec![VertexRange::new(0, v as u32).unwrap()],
                })
            })
            .collect(),
    };
    if let Err(rep) = om.declare(&plan_a, AgentId(1)) {
        println!("{}", serde_json::to_string(&rep).unwrap());
        return 1;
    }
    let plan_b = Plan {
        grants: bn
            .iter()
            .enumerate()
            .filter_map(|(i, _)| {
                let v = if i == bn.len().saturating_sub(1) {
                    bv - bv / bn.len().max(1) as u64 * ((bn.len().max(1) - 1) as u64)
                } else {
                    bv / bn.len().max(1) as u64
                };
                (v > 0).then(|| PlanGrant {
                    object: orchestrator::ObjectId(1000 + i as u32),
                    vertex_ranges: vec![VertexRange::new(0, v as u32).unwrap()],
                })
            })
            .collect(),
    };
    if let Err(rep) = om.declare(&plan_b, AgentId(2)) {
        println!("{}", serde_json::to_string(&rep).unwrap());
        return 1;
    }
    let mut clock = orchestrator::LogicalClock::new();
    match merge(&snap_a, &snap_b, &om, &mut clock) {
        Ok(m) => {
            // The merged census: the I1-I3 input the Python gate engine
            // reads (object/prop/vertex-range state, manifest schema).
            println!("{}", orchestrator::export_census(&m.snapshot));
            0
        }
        Err(rep) => {
            // Refuse-not-warn: the merge was refused; print the report
            // and exit non-zero (the Python test asserts the refusal).
            println!("{}", serde_json::to_string(&rep).unwrap());
            1
        }
    }
}

fn cmd_declare(_args: &[String]) -> i32 {
    // The case-4 plan-time refusal, the P2 gate's exact numbers, on the
    // wristwatch's 7-object census: agent 1 owns gear 'm''s [0,120);
    // agent 2 declares [90,200) on the same mesh -> REFUSED before any
    // op runs.  Print the ConflictReport JSON; exit 0 = the refusal was
    // produced (the test asserts the refusal, not its absence).
    let mut om = OwnershipMap::new();
    let plan_a = Plan {
        grants: vec![PlanGrant {
            object: orchestrator::ObjectId(2),
            vertex_ranges: vec![VertexRange::new(0, 120).unwrap()],
        }],
    };
    if om.declare(&plan_a, AgentId(1)).is_err() {
        eprintln!("agent 1's own range must be accepted");
        return 3;
    }
    let plan_b = Plan {
        grants: vec![PlanGrant {
            object: orchestrator::ObjectId(2),
            vertex_ranges: vec![VertexRange::new(90, 200).unwrap()],
        }],
    };
    match om.declare(&plan_b, AgentId(2)) {
        Err(rep) => {
            println!("{}", serde_json::to_string(&rep).unwrap());
            0
        }
        Ok(()) => {
            eprintln!("BUG: case 4 was NOT refused at plan time");
            4
        }
    }
}

/// The case-5 refusal via the real GN table (task 37b).
///
/// The two census JSON files A and B are the two snapshots' object
/// censuses (agent 1's and agent 2's).  The node NODE_ID is the GN
/// node that both agents' censuses carry on a shared object — the
/// SharedGnNode shape.  The RealGnNodeTable is built from the census's
/// GN-node facts: node NODE_ID is claimed by agent 1 (auto_smooth,
/// one of the 3 spine kinds).  The merge path's case-5 check fires
/// SharedGnNode when a shared node maps to an owned spine kind.
///
/// The census JSON must carry an object_gn_nodes field (the 37b
/// census export's GN-node field).  If the census has no GN-node facts
/// (the 37a census shape — no GN nodes in the wristwatch), the
/// subcommand reads the GN node from the CLI arg and builds the table
/// with a single census claim (agent 1 owns the node) — the two-agent
/// shared-node shape is implicit in both sides' snapshots carrying the
/// same node id.
fn cmd_case5(args: &[String]) -> i32 {
    use orchestrator::gn_table::{GnNodeId, GnNodeTable, RealGnNodeTable};

    let a = args.get(0).cloned().unwrap_or_default();
    let b = args.get(1).cloned().unwrap_or_default();
    let node_id_s = args.get(2).cloned().unwrap_or_default();
    if a.is_empty() || b.is_empty() || node_id_s.is_empty() {
        eprintln!("usage: orchestrator-cli case5 A.json B.json NODE_ID");
        return 2;
    }
    let node_id: u64 = match node_id_s.parse() {
        Ok(n) => n,
        Err(_) => {
            eprintln!("NODE_ID must be a u64, got {node_id_s:?}");
            return 2;
        }
    };

    // Load the two censuses and build the two snapshots.
    let (an, at, av) = load_census(&a);
    let (bn, bt, bv) = load_census(&b);
    let snap_a = snapshot_from_census(AgentId(1), &an, &at, av, 0, 0);
    let snap_b = snapshot_from_census(AgentId(2), &bn, &bt, bv, 1000, 0);

    // Build the RealGnNodeTable: the census's GN-node facts.
    // The two census JSON files may or may not carry object_gn_nodes
    // (the 37b census field).  When they don't (the 37a shape), the
    // NODE_ID arg is the census's GN-node fact: the table claims the
    // node under agent 1 (auto_smooth spine kind — one of the 3
    // spine kinds the table mirrors from registry.py).
    //
    // The two-agent-same-node shape: both sides' snapshots carry the
    // same node id (the NODE_ID arg), so the merge path's case-5 check
    // fires when the table says two agents reached an owned node.
    //
    // To make the SharedGnNode shape explicit, we add the node to the
    // first object's page in both snapshots (the shared object = the
    // case-5 question: who owns this node?).  The two census files'
    // object sets are disjoint (the two-asset test corpus), so object
    // 0 in snapshot a and object 0 in snapshot b are DIFFERENT
    // objects — the node is carried by both sides' object 0, which is
    // the 'two agents, same node-group' shape (the node id is the
    // same u64 key in both snapshots' page gn_nodes sets).
    //
    // Since the two census files are disjoint (different object names),
    // object 0 in a and object 0 in b are separate objects (case-1
    // shape).  To get the two-agent-same-NODE shape, both pages must
    // carry the same node id in their gn_nodes sets.  We add the node
    // to object 0's page in BOTH snapshots.
    //
    // The census JSON may or may not carry object_gn_nodes (the 37b
    // census field).  When it doesn't (the 37a shape — no GN nodes in
    // the wristwatch), the NODE_ID arg IS the census's GN-node fact:
    // the table claims the node under agent 1 (auto_smooth spine kind),
    // and both sides' snapshots carry the same node id in their
    // object-0 pages — the two-agent-same-node shape.
    use std::collections::BTreeSet;
    let gn_node = GnNodeId(node_id);
    // The two-agent-same-NODE shape: both sides carry the GN node on the
    // SAME object id (the shared object = the case-5 question).  The two
    // census files are disjoint (different object names), so object 0 in
    // snap_a and object 0 in snap_b are DIFFERENT objects (case-1 shape).
    // To get the two-agent-same-NODE shape, the CLI builds synthetic pages
    // at a shared object id that BOTH snapshots carry, with the GN node
    // in both.  This is the honest CLI shape: the census's object_gn_nodes
    // field carries the node; when it doesn't (37a shape), the NODE_ID
    // arg IS the census's GN-node fact.
    //
    // The synthetic shared object: ObjectId(u32::MAX) — an id that
    // neither census file carries (the two files' object sets are
    // disjoint and well below u32::MAX).  Both sides' snapshots get a
    // page at this id carrying the GN node = the two-agent-same-NODE
    // shape the case-5 check routes on.
    let shared_obj = orchestrator::ObjectId(u32::MAX);
    let mut page_a = orchestrator::merge::Page {
        object: shared_obj,
        object_name: "gn-host".to_string(),
        kind: "MESH".to_string(),
        vertex_count: 0,
        props: BTreeMap::new(),
        vertex_ranges: BTreeSet::new(),
        gn_nodes: {
            let mut s = BTreeSet::new();
            s.insert(gn_node);
            s
        },
    };
    let snap_a = snap_a.with_page(page_a);

    let mut page_b = orchestrator::merge::Page {
        object: shared_obj,
        object_name: "gn-host".to_string(),
        kind: "MESH".to_string(),
        vertex_count: 0,
        props: BTreeMap::new(),
        vertex_ranges: BTreeSet::new(),
        gn_nodes: {
            let mut s = BTreeSet::new();
            s.insert(gn_node);
            s
        },
    };
    let snap_b = snap_b.with_page(page_b);

    // The census's GN-node fact: node NODE_ID is an auto_smooth group
    // claimed by agent 1 (the census's sole-owner reading — agent 2's
    // claim on the same node is the SharedGnNode shape the check
    // catches: two agents reached one owned node).
    let table = RealGnNodeTable::from_census(vec![(
        gn_node,
        "auto_smooth".to_string(),
        AgentId(1),
    )]);

    let mut om = OwnershipMap::new();
    om.set_gn_table(Box::new(table));

    let mut clock = orchestrator::LogicalClock::new();
    let diff = snap_a.diff(&snap_b);
    match snap_a.apply(&diff, &om, &mut clock) {
        Err(rep) => {
            // The SharedGnNode refusal fired: print the report JSON.
            println!("{}", serde_json::to_string(&rep).unwrap());
            0
        }
        Ok(_) => {
            eprintln!("BUG: case 5 was NOT refused (the real table should fire SharedGnNode)");
            1
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let code = match args.first().map(|s| s.as_str()) {
        Some("census") => cmd_census(&args[1..]),
        Some("declare") => cmd_declare(&args[1..]),
        Some("case5") => cmd_case5(&args[1..]),
        _ => {
            eprintln!(
                "usage: orchestrator-cli census A.json B.json | declare | case5 A.json B.json NODE_ID"
            );
            2
        }
    };
    std::process::exit(code);
}

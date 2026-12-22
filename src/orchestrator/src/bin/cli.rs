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

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let code = match args.first().map(|s| s.as_str()) {
        Some("census") => cmd_census(&args[1..]),
        Some("declare") => cmd_declare(&args[1..]),
        _ => {
            eprintln!(
                "usage: orchestrator-cli census A.json B.json | declare"
            );
            2
        }
    };
    std::process::exit(code);
}

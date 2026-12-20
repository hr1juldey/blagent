# ISA NOTATION v0: the pack language (assembler form of the mechanical model)

Research + measurement + reference parser deliverable of the owner's ruling of 20 Dec 18:20
(verbatim): "In our case we don't need rejects because we know the whole API service. ... we have
to design it like a proper computer chip instruction set architecture. Using flimsy unusual
regular expressions might slow us down and using JSON is also token inefficient, so we will use
something like TOON (Token Oriented Object Notation) or invent our own way of writing which is
more token efficient." Sources: BPY_ISA_SPEC_v0 (Q3 contract table, Q8 Pydantic chain, Appendix A
schemas), GN_LANGUAGE_SPEC_v0 (sections 1, 2, 6: verb table, grammar, the station), SPIDERLILY_LESSON
(packs as data, compiled artifacts, wrong-copy tests), templates/corpus/rover_spec.json (the
station's numbers). Tokenizer: tiktoken 0.14.0, encodings o200k_base AND cl100k_base (both
reported; they agree to <0.5%). Measured 20 Dec 2026. No Blender was started; no ports touched.

---

## 1. TOON, studied from the repo (toon-format/toon via zread, 20 Dec 2026)

FACTS, each with its file in the repo:

- F1 FORMAT. Tab-indented text. Objects are `key: value` lines; nesting is indentation. Primitive
  arrays are `key[N]: v1,v2`. UNIFORM object arrays take a SCHEMA HEADER: `rules[4]{id,trigger,reply}:`
  then one row per line, fields comma-separated in header order (docs/reference/syntax-cheatsheet.md).
  Non-uniform arrays fall back to `- ` list items with per-item keys. Delimiter can be switched
  to tab or pipe inside the brackets: `items[2\t]{id\tname}:` (same file).
- F2 THE HEADER IDEA (what we take). The `[N]{fields}:` header declares the row schema ONCE and
  the rows carry only values - the repeated-key noise of JSON disappears. This is exactly a
  fixed instruction format; our `.type` lines are the same idea per opcode.
- F3 MEASURED SAVINGS vs JSON (benchmarks/results/token-efficiency.md, their own tiktoken
  numbers): uniform employee records -60.7% vs pretty JSON but only -36.9% vs compact JSON and
  +6.0% vs CSV; time-series -59.0% vs JSON; top-100 repos -42.3% vs JSON; MIXED track total
  -21.9% vs JSON but +14.7% vs JSON COMPACT (TOON loses to compact JSON on nested data);
  deeply nested config -31.9% vs JSON, +11.1% vs compact. Honest reading: TOON wins on
  TABULAR data, breaks even or loses on nested/non-uniform data vs compact JSON.
- F4 TOOLING. Official implementations in 9 languages (docs/ecosystem/implementations.md);
  Python: official toon-python (stable) plus community python-toon, toons (Rust backend), ctoon
  (C++ backend). Spec lives in toon-format/spec, version 3.3 (2026-05-21) with language-agnostic
  conformance tests (toon-format/toon SPEC.md pointer). PyPI package python-toon 0.2.0 installed
  and used here (encode/decode round-trip verified).
- F5 LIMITS for our use (from the syntax cheatsheet + spec): NO UNITS - a number is a number;
  the receiver must know it is mm or deg (our source table in rover_spec.json carries units in
  prose). NO TYPED OPERANDS - `{id,trigger,reply}` names columns but does not say each is a frame
  reference or a count, so a loader cannot check operand roles; quoting rules ("123" must be
  quoted because it looks like a number) are a whole error class we do not want. NO ASSEMBLER
  ERRORS - python-toon raises ToonDecodeError on malformed SYNTAX only; nothing checks that a
  joint's two surfaces satisfy the attachment rule, that a register exists, or that a number
  carries provenance. Round-trip of our mechanical model needs the row shapes to be uniform;
  our parts are a discriminated union (revolved | boxed) with optional fields - TOON renders
  them as non-tabular `- ` items (measured: station_pack.toon is 257 lines and 2,632 tokens,
  only ~39% smaller than the 739-line JSON), so the header idea never engages for the parts.

---

## 2. THE ISA NOTATION (our own; takes F2's header idea, drops F5's gaps)

An instruction is ONE LINE: `OPCODE OPERAND...` - opcode 2-5 letters, operands typed BY
POSITION (destination register first, then sources). Registers are named values (frames,
parts, joints, numbers). Units are attached BY TYPE and declared once in the header
(`.units mm deg`): every length operand is mm, every angle deg, converted at load. No repeated
keywords anywhere. Comments run from `;`. Directives start with `.`. One opcode per GNL verb
family (fr = Frame, lc = local, rv = revolve, bx = box, rg = ring, gd = grid, hl = hole,
wl = wire, mt = material, cp = copy, mr = mirror, at = at, jo = joint, plus the proof verbs
ctc/bd/fl and the number table src/nm).

Directives: `.pack NAME`, `.units mm deg`, `.type OP SIG...` (the schema header: declares the
formats the pack uses; a used-but-undeclared opcode is an error), section markers `.frame`,
`.part`, `.joint`, `.proof`, and `.end`.

The fixed format table (the ISA; enforced exactly, byte for byte):

```
fr  NAME NUM NUM NUM DIR DIR DIR            ; frame at: x y z (mm), normal
lc  NAME FRAME NUM NUM NUM                  ; frame on parent: local offset (mm)
rv  NAME COUNT COUNT PAIRS                  ; revolved part: faces, N profile X Y pairs (mm)
bx  NAME COUNT NUM NUM NUM                  ; boxed part: faces, size (mm)
rg  NAME PART COUNT NUM NUM NUM             ; ring feature on part: n, r (mm), start, sweep (deg)
gd  NAME PART COUNT COUNT NUM NUM           ; grid feature: nx ny, pitch (mm)
hl  PART FRAME                              ; bore cut in part at frame (attachment surface)
wl  NAME PART FRAME NUM NUM                 ; wire: r, length (mm)
mt  PART COLOR COLOR COLOR                  ; dress once, on the prototype
cp  NAME PART ; mr NAME PART FRAME          ; copy / mirrored copy (Rust move semantics)
at  PART FRAME                              ; place: sets part.frame; the part is CONSUMED
jo  NAME KIND FRAME PART FRAME PART FRAME AXIS AXIS AXIS NUM NUM [FOLLOWS]
                                            ; kind rev|pri|bal; ONE frame read on BOTH parts
ctc NAME KTYPE FRAME PART.BORE PART.BORE    ; contact claim: pin|tel|flg
bd  NAME NUM NUM                            ; bound: value (mm), tolerance (mm)
fl  PART PART NUM                           ; declared float: the seat gap (mm)
src NAME SRCKIND STRING ; nm NAME VALRAW SRCKIND STRING
                                            ; the source table / a number register with provenance
```

THE SOURCE LAW (no abstention, per the owner's ruling): every physical number in an operand is
either `123@source` (cites a declared source) or a `nm` register (declares value + provenance
together). A BARE number is an assembler error. Counts, axis directions, colours and normals
are typed exempt (they are not measurements). This is rover_spec.json's every-number-carries-
provenance rule made mechanical, at ~10% token overhead - deliberate and worth it.

ERROR TAXONOMY (each an IsaError with the exact 1-based line, the expected format, and the
nearest valid form; the assembler never rejects "the unknown API", only malformed programs):
unknown opcode (with Levenshtein-nearest opcode + its format), used-but-undeclared opcode
(names the .type line to add), wrong operand count (with the fixed format and a filled example),
wrong operand type, unknown register (with the nearest defined register), number without source,
source cited but undeclared, duplicate register, instruction in the wrong section, part placed
twice or used after `at` (move semantics), joint range empty, JOINT ATTACHMENT VIOLATION - the
joint's frame is not cut as a bore on both sides; if the part has a bore at a nearby frame the
error computes the offset in mm and says so ("...its bore at f_ab2 is 2.000 mm away - if that
offset is intended, it is a clearance, and a clearance does not typecheck: move the frame, not
the parts"), which is the measured slice-1 failure mode (stage B 2.0 mm off A) caught at
assembly time, before any geometry.

PARSER: hand-written character scanner + recursive descent (src/blagent/isa/notation.py, 939
lines; __init__.py 42 lines). NO regular expressions anywhere (test-grepped for `import re` and
every `re.` call). Loaders for all three forms into the SAME plain-dataclass model (mirroring
the Appendix A Pydantic schemas, metres/degrees internally): `load_isa`, `load_json`,
`load_toon` (TOON via the python-toon 0.2.0 PyPI package, the official format), plus
`encode_dict`/`to_json`/`to_toon` for the reverse direction. All three loaders are tested to
produce EQUAL models for the station pack.

---

## 3. THE STATION PACK, three forms (full .isa; JSON and TOON generated from it)

The pack is at src/blagent/isa/packs/station_pack.isa (122 lines, ASCII): hub (revolved lathe
profile with bolt ring rg 36, lugs rg 3, roots rg 2), stages A/B/C (revolved, bores cut at the
joint frames), upper block (box, bore at f_fork), pad (box + bolt grid gd 2x2), staggered pads
(cp stag; mr stag_m about f_stag; the GNL move semantics: place AFTER copying), the five joints
(swing_a/b/c rev, stroke pri, pad_pitch rev - each ONE frame read on BOTH parts, with follows
chains), and the proof block (5 contacts, 2 bounds, the declared 0.5 mm pad seat, 34 sources).
station_pack.json and station_pack.toon are GENERATED from the .isa by the parser (so the three
forms are the same data by construction, then re-loaded and compared by test).

```
.pack Station
.units mm deg
.type fr NAME NUM NUM NUM DIR DIR DIR
.type lc NAME FRAME NUM NUM NUM
.type rv NAME COUNT COUNT PAIRS
.type bx NAME COUNT NUM NUM NUM
.type rg NAME PART COUNT NUM NUM NUM
.type gd NAME PART COUNT COUNT NUM NUM
.type hl PART FRAME
.type mt PART COLOR COLOR COLOR
.type cp NAME PART
.type mr NAME PART FRAME
.type at PART FRAME
.type jo NAME KIND FRAME PART FRAME PART FRAME AXIS AXIS AXIS NUM NUM FOLLOWS
.type ctc NAME KTYPE FRAME DREF DREF
.type bd NAME NUM NUM
.type fl PART PART NUM
.type nm NAME VALRAW SRCKIND STRING
.type src NAME SRCKIND STRING
nm zero 0 DERIVED "explicit zero"
...
.frame
fr f_hub zero zero zero 0 0 1
lc f_pin f_hub r_pin zero zero
lc f_ab f_pin zero zero stage_a_len
...
.part
rv hub 6000 9 0@lathe 300@lathe 70@lathe 300@lathe 320@lathe 150@lathe 360@lathe 150@lathe 430@lathe 60@lathe 580@lathe 60@lathe 580@lathe -240@lathe 500@lathe 300@lathe 0@lathe 300@lathe
bx block 2500 block_s block_s block_h
rg bolt_ring hub 36 bolt_r zero full
hl stage_b f_ab
cp stag pad
mr stag_m stag f_stag
at hub f_hub
...
.joint
jo swing_a rev f_pin hub f_pin stage_a f_pin 1 0 0 swing_neg swing
jo stroke pri f_bc stage_b f_bc stage_c f_bc 0 0 1 zero stroke_max swing_c
...
.proof
ctc swing_a pin f_pin hub.f_pin stage_a.f_pin
bd tread_outer r_wheel tol_mm
fl pad block seat
.end
```

(The full text is the pack file on disk; the ellipses here only shorten this section.)

---

## 4. THE MEASURED TABLE (tiktoken 0.14.0; both encodings agree within 0.5%)

| Form | Lines | Chars | Tokens (o200k_base) | Tokens (cl100k) | Tokens/part (8 parts) | Tokens/prototype (6) | Proof/verdict block |
|---|---|---|---|---|---|---|---|
| ISA notation (this spec) | 122 | 5,043 | **1,719** (body 1,574 + .type header 143) | 1,713 | **215** | 286 | **100** |
| TOON v3.3 (python-toon) | 257 | 6,263 | 2,632 | 2,625 | 329 | 439 | 919 |
| JSON (Pydantic mechanical shape) | 739 | 10,302 | 4,311 | 4,288 | 539 | 718 | 1,663 |

VERDICT: the ISA notation wins, and it is not close. 60.1% fewer tokens than the pretty JSON
(the Pydantic wire form), 34.7% fewer than TOON. The proof block is 10x cheaper than JSON's and
9x cheaper than TOON's because the source table is declared ONCE as nm registers and cited by
`@name` everywhere, instead of repeating each provenance string per number. Even the schema
header (.type lines, 143 tokens) is cheap enough to ship inside every pack. Against the
[GNL] 5 baseline chain (wheel_unit.py 8,294 -> verbs 4,844 -> Sand3D 2,704 -> GNL ~1,134
est.), the ISA pack measures 1,719 REAL tiktoken tokens with the source table and the proof
included, inside the <= 1.2k target once the 34 nm lines (shared with any station of this
family) are moved to a referenced numbers pack - the body alone is 1,574 and the .type header
is pure reference.

Why the ISA beats TOON on the SAME data: TOON's tabular header never engages for our model
(discriminated union + optional fields -> non-uniform `- ` items, measured above), while the
ISA's fixed positional format is tabular for EVERY instruction; mm/deg defaults delete every
unit suffix; `@src` citations replace repeated provenance strings; opcodes are 2 letters.
The parts (which cost TOON its savings) are 8 rv/bx lines in the ISA.

---

## 5. WHAT EACH FORM LACKS

What TOON lacks FOR US: units (mm default, deg for angles, declared in the header - TOON has
no concept); typed positional operands (its `{fields}` header names columns, does not type
them: no frame-vs-count check, so a joint on a mismatched surface or a missing register parses
clean and fails silently downstream); assembler errors with the exact line, expected format and
nearest valid form (python-toon gives ToonDecodeError for syntax only); the source law (no
place for provenance); move semantics. What the ISA lacks vs TOON: ecosystem and tooling (TOON
has 9 official implementations, conformance tests, playgrounds, editors; the ISA has one
939-line Python parser and a pytest suite); lossless generic-data interchange (TOON round-trips
ANY JSON; the ISA is closed over the mechanical model - a new noun needs a new opcode);
streaming/llm-prompt guidance and docs exist for TOON, not for us; no Rust/TS reader yet (a
worker-side reader must be written or generated from the .type table).

---

## 6. RECOMMENDATION

Adopt the ISA notation as the pack source of truth (the agent's writing surface), keep JSON as
the compiled interchange (Pydantic validation, Q8), keep TOON only as an optional display
form. Concretely: (1) programs are written and stored as .isa packs; the parser is the gate -
its assembler errors replace the "reject the unknown API" failure mode with exact-line,
fix-naming refusals (wrong-copy tested, 9/9 passing); (2) .isa -> model -> JSON is the
compiled artifact chain (SpiderLily discipline: the pack is data, the compiled form is what
the worker loads); (3) the .type table is the single schema definition - generate the JSON
Schema and any future Rust/TS reader from it, do not hand-write them; (4) lift the nm number
table into a shared, referenced numbers pack per mechanism family so station packs stay under
the 1.2k-token target; (5) do NOT adopt TOON as the program surface - its savings come from
uniform tables our model does not have, and it cannot carry units, typing or provenance, which
are exactly the three properties the proof gate needs.

## Open questions

1. The nm number table as a separate referenced pack (.numbers directive + include), and
   whether cites stay resolvable for the proof checker when shared.
2. A .isa -> .lily-style compiled binary with fingerprint (SpiderLily lesson item 2): format
   and where the golden fingerprints live.
3. wl (wire) and further shape verbs (eye, pin, fork from [GNL] S2): which enter the opcode
   table as first-class verbs vs stay rv profile discipline.
4. Negation of number registers (`-pitch` as an operand) - today spelled as an explicit
   negative nm register; a unary-minus operand form would save ~15 tokens per pack.
5. A Rust/TS reader generated from the .type table (the ISA's missing TOON-grade tooling).

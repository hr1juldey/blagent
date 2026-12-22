# The places of ছায়ার পাখি (where the audio happens)

Two cities, Mumbai and Bengaluru (owner, 19 Dec 2026). Built from the script's own headings. Meters. Rooms by the
HouseGN program from `places.json`; one Speaker per speaking character per scene, aimed at the one it speaks to;
a LISTEN empty at the camera (the listener for the ray tracing). Voice over (ARKA_VO, CHHOTO_VO) is never in a room.

A Blender speaker sounds along its local minus Z (a camera's axis) and defaults to a 360 degree cone: omni,
aimed at the floor. Every speaker here carries a cone by kind (inner, outer, level outside) and a facing point:

- body: inner 70, outer 140, outside 0.35
- screen: inner 50, outer 100, outside 0.4
- phone: inner 90, outer 180, outside 0.5
- pa: inner 60, outer 120, outside 0.4
- machine: inner 360, outer 360, outside 1.0

## icu_room  (4.6 by 3.8 m, 2.8 m ceiling): scenes S1, S5, S7, S8, S10, S11

Mulund, Mumbai: the room the film lives in, 4.6 by 3.8 m, one window, one door.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| SABITRI | body | 0.7 2.9 1.5 | 1.3 2.3 0.8 | S1, S5, S7, S8, S10, S11 | 19 |
| CHHOTO_screen | screen | 2.1 2.95 0.98 | 2.7 2.2 1.2 | S5, S7, S8, S10 | 15 |
| ARKA_decoded | screen | 2.1 2.95 0.98 | 2.7 2.2 1.2 | S5, S11 | 6 |
| MEERA | body | 2.7 2.2 1.2 | 1.3 2.3 0.8 | S5, S8, S10, S11 | 18 |
| PRITHWISH_door | body | 4.4 1.9 1.5 | 1.5 2.3 0.8 | S5, S10, S11 | 9 |
| TECH | body | 3.6 0.6 1.5 | 2.75 1.7 1.0 | S5 | 1 |
| VENTILATOR | machine | 0.55 3.2 1.0 | 0.55 3.2 0.0 | P, S1, S5, S7, S8, S10, S11 | 0 |

Listener (camera): 4.2 0.5 1.5.  Surfaces: tile floor, paint walls, white ceiling; absorbers: bedding, curain, meera_chair.

## stairwell  (4.0 by 2.6 m, 3.4 m ceiling): scenes S2

the Mumbai hospital stairwell: hard concrete, nothing soft, every word rings.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| MEERA | body | 2.2 0.9 1.35 | 1.9 0.45 1.05 | S2 | 8 |
| CHHOTO_phone | phone | 1.9 0.45 1.05 | 2.2 0.9 1.35 | S2 | 7 |

Listener (camera): 3.6 2.3 1.6.  Surfaces: concrete floor, concrete walls, concrete ceiling; absorbers: none.

## car_bypass  (1.9 by 1.5 m, 1.25 m ceiling): scenes S3, P

the Eastern Express Highway, Mumbai: outside 7 m of wet asphalt, no wall for 60 m; rain is the room.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| PHONE_arka_voicemail | phone | 0.95 0.75 0.72 | 0.45 0.4 1.1 | S3 | 0 |
| WINDSCREEN_WIPERS | body | 0.95 0.05 1.0 | 0.45 0.4 1.1 | S3, P | 0 |

Listener (camera): 0.45 0.4 1.1.  Surfaces: fabric floor, car walls, fabric ceiling; absorbers: seats.

## ot_corridor  (14.0 by 2.6 m, 2.8 m ceiling): scenes S4

the Mumbai hospital OT corridor: 14 m of tile, the longest room in the film; words arrive twice.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| PRITHWISH | body | 6.6 2.0 1.2 | 7.4 1.0 1.5 | S4 | 3 |
| CLEANER | body | 3.2 1.3 1.5 | 6.6 2.0 1.2 | S4 | 2 |
| MEERA | body | 7.4 1.0 1.5 | 6.6 2.0 1.2 | S4 | 4 |

Listener (camera): 12.5 1.3 1.5.  Surfaces: tile floor, paint walls, white ceiling; absorbers: none.

## home_office  (3.6 by 3.0 m, 2.7 m ceiling): scenes S6, S10

Koramangala, Bengaluru: small, wood floor, two screens a metre from his face.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| PRITHWISH | body | 1.8 0.95 1.2 | 1.4 0.38 0.75 | S6, S10 | 20 |
| CHHOTO_monitor | screen | 1.4 0.38 0.75 | 1.8 0.95 1.2 | S6, S10 | 12 |
| MEERA_screen | screen | 2.2 0.38 0.75 | 1.8 0.95 1.2 | S6, S10 | 7 |
| VIKRAM_phone | phone | 2.9 0.7 0.4 | 1.8 0.95 1.2 | S6 | 13 |

Listener (camera): 1.8 1.6 1.5.  Surfaces: wood floor, paint walls, white ceiling; absorbers: chair.

## airport_lounge  (18.0 by 12.0 m, 4.5 m ceiling): scenes S6

Kempegowda, Bengaluru: 18 by 12 by 4.5, the one room where a voice is small.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| PRITHWISH | body | 9.4 7.0 1.2 | 9.65 7.0 1.25 | S6 | 16 |
| MEERA_phone | phone | 9.65 7.0 1.25 | 9.4 7.0 1.2 | S6 | 5 |
| PA | pa | 9.0 10.5 4.4 | 9.0 10.5 0.0 | S6 | 0 |

Listener (camera): 11.0 5.0 1.4.  Surfaces: tile floor, glass walls, white ceiling; absorbers: bench_row.

## durgapur_verandah  (5.0 by 2.2 m, 3.0 m, open): scenes S7

Matunga, Mumbai: open to the courtyard on one side, no ceiling and half its walls.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| MAA | body | 2.9 1.9 1.2 | 3.0 1.95 1.25 | S7 | 6 |
| CHHOTO_landline | phone | 3.0 1.95 1.25 | 2.9 1.9 1.25 | S7 | 6 |

Listener (camera): 1.0 1.1 1.5.  Surfaces: tile floor, paint walls, none ceiling; absorbers: maa_chair.

## construct_flat  (7.0 by 5.0 m, 3.2 m ceiling): scenes S8, S9, S10

Bengaluru, the provider's city: gold that rings; the library is one wall of paper; Chhoto alone in the middle.

| speaker | kind | at (x y z) | faces | scenes | lines |
|---|---|---|---|---|---|
| CHHOTO | body | 3.5 2.5 1.5 | 1.8 3.4 1.5 | S8, S9, S10 | 19 |
| ARKA_projection | body | 1.8 3.4 1.5 | 3.5 2.5 1.5 | S9 | 11 |

Listener (camera): 5.8 1.2 1.5.  Surfaces: gold floor, gold walls, gold ceiling; absorbers: library_wall.

## Voice over (with the listener, never in a room)

ARKA_VO 23 lines, CHHOTO_VO 4 lines.

## What is not decided yet

- The ray tracing of sound starts after the owner walks through these rooms (his hold, 19 Dec 2026).
- Voices: Orko's reference sample is with the owner; other voices come from him; IndicF5 is installed in blvoice.
- A Speaker carries its line ids in `spk_lines`; binding the VSE sound strips to speakers is the next step.

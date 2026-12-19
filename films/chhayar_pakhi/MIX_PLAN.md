# ছায়ার পাখি (CHHAYAR PAKHI) — songs and mix plan

Compiled from the cue DSL, songs.json and mix.json in this vault. Edit those, not this file.

## Law

- All audio renders through the 3D ray-traced scene, except songs (owner). Songs sit on the music bus with no room.
- Silence is scored: a written silence admits no music and no dialogue; ambience continues.
- Rights: Tagore's compositions (d. 1941) are public domain in India since 2002; recordings are not. Every song is a generated rendition (ACE-Step 1.5), never a recording.
- Word times are estimates until audio exists; measured.csv overrides cue by cue.
- NO ray tracing of sound until the rooms are decided (owner, 19 Dec): dialogue and sfx are made dry first, placed and rendered only after the blockout lock

## Prosody and emotion (the voice contract)

- Every spoken line is compiled to phrases and sub-phrases, each with a DYNAMIC emotion vector (valence, arousal, dominance, intensity), rendered, judged by emotion2vec, and actuated until the judge accepts: a closed loop, never prompt and pray.
- 39 of 202 lines carry a written direction (provenance: script). The other 163 are asked from the owner or inferred by the compiler, and every one is labelled by provenance; nothing is silently guessed.
- Breath is the tell: Arka's lines carry breath, Chhoto's never do; the decoded voice is slow with breath. The breath rule is a knob on the loop, not a hope.

## Sequence (chronological)

| t | scene | cue | what | form | diegetic | engine | bus | gain | in / out | rule |
|---|---|---|---|---|---|---|---|---|---|---|
| 00:58.0–01:10.0 | P | P-010 | **Bipode More Rokkha Koro** (1906, Iman-Kalyan) | hummed, no lyrics | diegetic | voice tier (a person humming in the room) | dialogue | -10 dB | 1.5s / 2s | A person humming in the room is sound IN the room, not a song track, so it takes the room. Its idea: do not spare me the danger; let me bear it. |
| 05:16.5–05:16.5 | S3 | S3-012 | **Je Rate Mor Duarguli Bhanglo Jhore** (1914, Bageshree) | instrumental swell | score | ace-step | music | -6 dB | 8s / 0s | cut at 05:16.5 (hard at the impact (the next sfx in the scene)); Voice rule 4: the impact gets no music. The swell exists to be cut. v2 places the M() after the last line, so it gets 0 s before the cut: move the M() above the last two V.O. lines (or off=-14) so it swells UNDER them. |
| 10:55.8–11:20.8 | S5 | S5-030 | **Bipode More Rokkha Koro** (1906, Iman-Kalyan) | instrumental, pulse at 72 BPM | score | ace-step | music | -14 dB | 2s / 3s | duck under dialogue; The bass pulse follows the EEG; ducked under the surgeon's lines, the technician and the decoder's first word. |
| 22:06.5–22:16.5 | S10 | S10-023 | **Dinguli Mor Sonar Khanchay** (1918, Iman-Purvi) | single felt-piano line, no voice | score | ace-step | music | -8 dB | 1s / 4s | Enters as the door opens. The cage the days could not stay in; the shadow-birds. |
| 22:55.8–23:09.8 | S11 | S11-008 | **Jakhon Esechhile Andhokare** (1924, Pilu-Barwan) | instrumental, sparse | score | ace-step | music | -16 dB | 3s / 1s | duck under replay; ends where the voicemail ends; The garland left on the path, meant for someone: the ring and the voicemail. Under the replay, never over it. |
| proposed | S11 | — | **Tumi Robe Nirabe** (1895, Behag) | esraj only, no vocal | score | ace-step | music | -8 dB | 4s in | not in the DSL: from MEERA's grammar line ('...সারাজীবন অপেক্ষা করব') under the final V.O. to BLACK, about 40 s | v1 planned it ('the ventilator is just a ventilator now'); v2 has no music after the voicemail. Proposed, not in the DSL: add an M() line to accept it. |

## Candidates not placed

- **Tomar Pujar Chhole** (1914, Pilu): an old record, crackle, a real and ruined voice — v1 scene 6: Prithwish plays a record in the data hall; v2's S6 is the home office with no record. Bring it back only with the scene. If placed: bus sfx (a device in the room, ray-traced), gain -12, under the last four lines.
- **Bhenge Mor Ghorer Chabi** (1918, Baul): hummed by Chhoto — v1 scene 9; v2's S9 (Body and Shadow) has no music. A copy humming is a screen humming: bus dialogue through the tablet speaker, gain -16, under 'তুমি থাকো'.

## Buses and the VSE channel map

| channel | bus | strip | render | gain |
|---|---|---|---|---|
| 1 | scenes | color | — | — |
| 2 | dialogue | sound | 3d | 0 |
| 3 | music | sound | none | -8 |
| 4 | sfx | sound | 3d | -4 |
| 5 | silence | color | none | — |
| 6 | subtitles | text | — | — |

Markers: scene titles at scene starts; song titles at music cue starts.

**dialogue engine**: voice tier: Parler (caption) / Dhee-Indic-F5 (clones); the loop is judged by emotion2vec
**dialogue emitters**:
- ARKA: at the bed, mouth height, face up (he cannot speak: his lines are V.O. or DECODED)
- ARKA_VO: inner voice: emitter at Arka's own head, distance 0 — the room leaks in, nothing else
- ARKA_DEC: the decoder speaker on the bedside tablet: small speaker, no room of its own, breath between words
- CHHOTO: the tablet speaker ( Construct lines are dry and close: a screen, not a room )
- CHHOTO_VO: same tablet, closer ( his thoughts have no room at all )
- MEERA: standing or sitting where the blockout places her: chair beside the bed, stairwell, corridor
- MEERA_REC: the phone speaker on the car mount ( recorded: band-limited, no room )
- SABITRI: at the bed, beside him
- PRITHWISH: home office / airport lounge / doorway
- MAA: the phone at his ear, held by Sabitri-di
- OTHER: where the blockout places the speaker
**music engine**: ACE-Step 1.5 instrumental renditions (songs are exempt from the 3D render: owner law)
**sfx engine**: Stable Audio 3 medium; emitters at the source
**sfx emitters**:
- ventilator: the machine at the bed head, 12 breaths a minute, under everything
- beep: the monitor at the bedside
- rain: outside the window, through the glass transmission (GLASS_8BAND), louder when Sabitri-di opens it
- phone: the phone speaker: beep, voicemail, the restored record
- impact: tyres and impact: the car interior, then nothing but rain
- click: the bridge switch at the bed

## Order of rendering

1. story lock
2. voice: every spoken cue -> phrases -> sub-phrases -> emotion vector (provenance: script, asked, or inferred) -> render -> judge (emotion2vec) -> actuate: the closed loop, never prompt and pray
3. songs: one stem per music cue, no room (songs are exempt)
4. sfx: one DRY stem per sfx cue
5. rooms decided: the spaces of the film are fixed (blockout lock) — nothing is ray traced before this
6. 3d: emitters placed in the locked rooms, Steam Audio renders dialogue + sfx
7. mix: strips at cue frames, ducking by volume keyframes, master to target LUFS
8. quality gate, measured: spectrogram (librosa) shows no exploding start on any stem or the master; LUFS at target; true peak under the ceiling; dialogue direct path never under the reverb; silence strips hold no music or dialogue

Master: -16 LUFS. Ducking: −10 dB by volume keyframes on the music strip while a dialogue or replay strip is live.

## Quality gate (measured, never by ear alone)

- Loudness: -16 LUFS integrated; true peak under -1.0 dBTP.
- Spectrogram: librosa: every stem and the master checked for an exploding start (the 18 Dec ray-traced render blew up at the start)
- Intelligibility: dialogue: the direct path never sits under the reverb; a line stays readable through the room
- Judging: never by ear alone: numbers from librosa and the emotion judge, shown to the owner

## Silence strips (channel 5)

- 00:41.5–00:43.5 P-007: Silence. Only the ventilator.
- 01:19.6–01:24.6 S1-003: She counts ten under her breath. She never assumes.
- 03:05.7–03:07.2 S2-007: Behind him, the rain keeps falling.
- 03:41.6–03:44.1 S2-018: She looks at her hands. They are shaking.
- 05:16.5–05:19.5 S3-014: SILENCE. Rain only. No music, no score.
- 05:49.4–05:52.4 S4-006: The cleaner nods as if he's heard worse. He keeps mopping.
- 06:28.0–06:39.0 S4-013: Eleven seconds. The ventilator. Then his eyes rise, slowly, and hold.
- 07:23.0–07:24.5 S5-003: Down.
- 07:27.3–07:28.8 S5-005: Down.
- 07:33.0–07:34.5 S5-007: Down.
- 10:39.3–10:42.3 S5-026: Up. Without hesitation.
- 13:13.4–13:15.9 S6-019: Prithwish winces. The racks are not here; only a refrigerator hum from the kitchen.
- 15:05.2–15:07.2 S6-038: A beat. He turns his cup a quarter-turn on its saucer.
- 17:05.0–17:07.0 S7-014: Down. Not angry.
- 18:01.2–18:03.2 S8-010: The room tightens.
- 18:26.9–18:29.4 S8-016: His eyes rise. Yes.
- 18:37.9–18:40.4 S8-019: Down. Down.
- 21:46.8–21:48.8 S10-018: His eyes go up.
- 21:51.4–21:55.4 S10-020: His eyes are still up. They do not move. She will say later she doesn't know which question he answered.
- 22:34.9–22:37.9 S11-003: Down. She nods. She opens the curtains. First light.
- 22:47.7–22:50.7 S11-006: Meera's whole body folds. She says nothing. She takes her phone out of her bag.
- 23:03.8–23:06.8 S11-010: SILENCE.
- 24:39.4–24:43.4 S11-032: BLACK. One voice stops. We cannot tell which.

# Bengali/Hindi/English voice + prosody + emotion — open, free, local

Research 18 Dec 2026 (owner brief: "the problem is not voice, the
problem is prosody — and emotions"). Goal: film-acting-grade spoken
Bengali with embedded emotion, tri-lingual, no Sarvam/ElevenLabs bills,
runs on 5700X + RTX 3060 12GB (GPU busy with Chintak runs — CPU
auditions at ≤8 threads).

## The verified landscape

| Model | Languages | Voices | Emotion/prosody control | License | Fit |
|---|---|---|---|---|---|
| ai4bharat/indic-parler-tts | 21 (Bengali official) | 69 total; Bengali: Arjun, Aditi, Tapan, Rashmi, Arnav, Riya (rec: Arjun, Aditi) | CAPTION text: emotion tags (Bengali officially: anger/sad/happy/fear/disgust/surprise/narration/conversation/news/command) + rate, pitch, expressivity, reverb, distance | Apache 2.0 | 0.9B, CPU-slow/GPU-fast |
| ai4bharat/IndicF5 | 11 Indic | zero-shot CLONING from 5-10s reference | emotion comes FROM the reference clip (emotional reference = emotional output) | CC-BY-NC? gated on HF (check) | 0.4B, fast flow-matching |
| dheeyantra/dhee-indic-f5 | 11 Indic + Indian English, code-mixed | same cloning | same reference mechanism; cleaner code-mixed text | check card | fine-tune of IndicF5 |
| ehzawad/indicf5-bangla-tts | Bengali (Bangladeshi female) | 1 voice, zero-shot | reference-based | open | single-voice |
| Qwen3-TTS-12Hz-1.7B (CustomVoice/VoiceDesign) | 10 — NO Bengali, NO Hindi | 9 presets | natural-language control of timbre, emotion, prosody (VoiceDesign) | Apache 2.0 | reference design, not usable directly |
| GLM-TTS (zai-org) | Chinese + mixed English | cloning | emotion-expressive, RL-tuned | MIT? | NO Bengali — out |
| Sarvam Bulbul | Bengali/Hindi/EN | many | paid API ₹30/10k chars | closed | out (owner: no pay) |
| Maya TTS | Hindi-class, 1 voice | 1 | none published | open | owner has it; not film-acting prosody |

## The two real mechanisms for emotion/prosody

1. TEXT-CONDITIONED (Parler caption): you write "Arjun speaks slowly,
   low pitch, trembling, sad, very close recording" — the model obeys.
   Deterministic, scriptable, no reference audio. Weaker at raw acting.
2. REFERENCE-CONDITIONED (IndicF5 family): you give a 5-10s clip of a
   voice speaking WITH the emotion you want — the clone carries the
   prosody over. Strongest film-acting potential; needs an emotional
   reference bank.

## The free emotional reference bank (the missing ingredient)

- SUBESCO (SUST Bangla Emotional Speech Corpus): 7h+, 6 emotions
  (anger, disgust, fear, happy, neutral, sad), 20 speakers, female+
  male. PLOS One 2021, Sultana et al.
- BanglaSER: 34 balanced speakers, 5 emotions, acted (Das et al. 2022).
- BANSpEmo: 12 sentences x 6 emotions (small).
These are exactly the clips an F5-class cloner needs as emotion
references — and the training data for a fine-tune.

## The judge (my substitute ears — the owner listens, the model scores)

emotion2vec_plus_large (emotion2vec/+, universal SER, cross-lingual):
score every generated line; regen when the predicted emotion disagrees
with the script's intent. This turns "I can't hear" into a measurable
gate: intent label vs SER label, plus the owner's ear on auditions.

## What the Google AI Mode thread did NOT research (gaps found)

1. No model choice at all — "I can generate voice very well. No
   problem" (line 37/176); voice was assumed solved.
2. Emotion control mechanisms (caption vs reference conditioning).
3. Bengali emotional corpora (SUBESCO/BanglaSER/BANSpEmo) — none named.
4. Speech-emotion RECOGNITION as a QA judge (emotion2vec+).
5. The Parler caption compiler (script emotion markup -> generation
   prompt) — the "how to write the script with emotions embedded"
   answer.
6. Qwen3-TTS VoiceDesign-style natural-language voice+prosody design.
7. Fine-tuning path: LoRA IndicF5/IndicParlerTTS on SUBESCO for
   Bengali emotional depth.
8. Multi-voice casting (Parler's 6 Bengali voices vs cloned bank).
9. Prosody QA metrics (emotion2vec agreement, MOS predictors).
10. Code-mix handling (Dhee-Indic-F5 exists precisely for Bengali-
    English mixed dialogue).

## The blagent voice tier (design, follows the maker law)

- INSIDE blagent: the script emotion MARKUP (front-matter + inline
  tags in vault dialogue), the caption COMPILER (markup -> Parler
  captions / reference-clip selection), the voice BANK manifest
  (character -> voice/reference), the emotion2vec QA GATE, the
  audition harness. All math/format, no models.
- OUTSIDE: the TTS engines themselves (pulled, never vendored) — same
  doctrine as ComfyUI/Ideogram.
- Loop: script line -> (voice, emotion, prosody) -> caption or
  reference -> TTS render -> emotion2vec verdict -> accept/regen ->
  measured cue sheet -> VSE stem -> audio-first mix (anime-studio
  doctrine: audio IS the timeline).

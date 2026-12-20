#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ছায়ার পাখি (CHHAYAR PAKHI) - v2 dialogue + timing source of truth.

Edit lines in the SCRIPT section below, then run:  python build_v2.py
It regenerates: screenplay .md, full .srt, dialogue-only .srt, timing .csv

CALIBRATION: the speaker rates are PLANNING estimates (syllables/second), not measured.
After your first TTS/voice pass, run measure_wavs.py to write measured.csv, then rerun
this script: measured durations override the estimates cue by cue.
"""
import re, csv, math, textwrap, sys
from pathlib import Path

OUT = Path(__file__).resolve().parent

# ------------------------------------------------------------------ timing model
RATES = {  # articulation rate, syllables per second (Bengali); English = x ENG_FACTOR
    "ARKA_VO": 4.0, "ARKA": 4.7, "CHHOTO": 5.2, "CHHOTO_VO": 5.0, "MEERA": 4.6,
    "PRITHWISH": 4.5, "SABITRI": 4.1, "VIKRAM": 4.9, "MAA": 4.0, "PARAMEDIC": 5.8,
    "CLEANER": 4.2, "MEERA_REC": 5.0, "TECH": 5.0,
}
ENG_FACTOR = 0.95
DEC_SEC_PER_WORD = 1.55          # Arka's decoded voice: ~39 words/min (real speech BCIs: 15-78 wpm)
DEFAULT_GAP = 0.30               # turn-taking gap after each spoken line
SCENE_GAP = 1.0
PUNCT = {",": 0.18, ";": 0.25, ":": 0.22, "-": 0.0, "\u2014": 0.28, "\u2013": 0.28,
         "\u0964": 0.38, ".": 0.38, "?": 0.40, "!": 0.32, "\u2026": 0.55}

NAMES = {"ARKA_VO": "ARKA (V.O.)", "ARKA": "ARKA", "ARKA_DEC": "ARKA (decoded)",
         "CHHOTO": "CHHOTO", "CHHOTO_VO": "CHHOTO (V.O.)", "MEERA": "MEERA",
         "MEERA_REC": "MEERA (recorded)", "PRITHWISH": "PRITHWISH", "SABITRI": "SABITRI-DI",
         "VIKRAM": "VIKRAM", "MAA": "MAA", "PARAMEDIC": "PARAMEDIC", "CLEANER": "CLEANER",
         "TECH": "TECHNICIAN"}

BN = re.compile(r"[\u0980-\u09FF]+")
TOK = re.compile(r"[\u0980-\u09FF]+|[A-Za-z][A-Za-z'\u2019\-]*")
CONS = {chr(c) for c in range(0x0995, 0x09BA)} | {chr(0x09DC), chr(0x09DD), chr(0x09DF)}
INDEP = {chr(c) for c in range(0x0985, 0x0995)}
SIGNS = {chr(c) for c in (0x09BE, 0x09BF, 0x09C0, 0x09C1, 0x09C2, 0x09C3, 0x09C4,
                           0x09C7, 0x09C8, 0x09CB, 0x09CC)}
VIRAMA = chr(0x09CD)
MODS = {chr(0x0981), chr(0x0982), chr(0x0983)}


def bn_syll(word):
    nuclei = []   # ('E'|'I')
    n = len(word)
    last_cons_inherent = None
    for i, ch in enumerate(word):
        if ch in INDEP or ch in SIGNS:
            nuclei.append("E")
        elif ch in CONS:
            nxt = word[i + 1] if i + 1 < n else ""
            if nxt == VIRAMA or nxt in SIGNS:
                continue
            nuclei.append("I")
    # drop word-final inherent vowel (schwa deletion) if the word ends in a bare consonant
    tail = [c for c in word if c not in MODS]
    if tail and tail[-1] in CONS and nuclei and nuclei[-1] == "I" and len(nuclei) > 1:
        nuclei.pop()
    total = 0.0
    for idx, t in enumerate(nuclei):
        if t == "E" or idx == 0 or idx == len(nuclei) - 1:
            total += 1.0
        else:
            total += 0.45
    return max(total, 1.0)


def en_syll(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def count(text):
    words = syl_bn = syl_en = 0
    for t in TOK.findall(text):
        words += 1
        if BN.fullmatch(t):
            syl_bn += bn_syll(t)
        else:
            syl_en += en_syll(t)
    return words, syl_bn, syl_en


def speech_seconds(spk, text, kind):
    words, sb, se = count(text)
    if kind == "DEC":
        return words * DEC_SEC_PER_WORD, words, sb + se
    r = RATES[spk]
    sec = sb / r + se / (r * ENG_FACTOR)
    sec += sum(PUNCT.get(c, 0.0) for c in text)
    return sec, words, sb + se


# ------------------------------------------------------------------ script DSL
cues = []
_scene = [0]


def H(sid, bn, en, place):
    cues.append(dict(k="H", sid=sid, bn=bn, en=en, place=place))


def A(text, dur):
    cues.append(dict(k="A", text=text, dur=dur))


def X(text, dur):
    cues.append(dict(k="X", text=text, dur=dur))


def R(text, dur):  # replayed audio (not counted as new dialogue)
    cues.append(dict(k="R", text=text, dur=dur))


def M(name, note, dur, off=0.0):
    cues.append(dict(k="M", name=name, note=note, dur=dur, off=off))


def F(text, dur, off=0.0):
    cues.append(dict(k="F", text=text, dur=dur, off=off))


def D(spk, bn, en, d="", pre=0.0, post=0.0):
    cues.append(dict(k="D", spk=spk, bn=bn, en=en, d=d, pre=pre, post=post))


def V(spk, bn, en, d="", pre=0.0, post=0.0):
    cues.append(dict(k="V", spk=spk, bn=bn, en=en, d=d, pre=pre, post=post))


def DEC(bn, en, d="", pre=0.0, post=0.0):
    cues.append(dict(k="DEC", spk="ARKA_DEC", bn=bn, en=en, d=d, pre=pre, post=post))


# ================================================================== SCRIPT
# ---------- PROLOGUE
H("P", "গণতি", "The Count", "BLACK")
A("BLACK. A ventilator breathes twelve times a minute. Rain on glass, grey and real. Faintly, where there is no car, windscreen wipers.", 5)
F("Ventilator 12/min under everything. Wiper sound very low, never explained.", 58)
V("ARKA_VO", "তিনশো একচল্লিশ দিন। আটহাজার একশো চুরাশি ঘণ্টা।",
  "Three hundred forty-one days. Eight thousand one hundred eighty-four hours.", "dry, exact, amused at himself")
V("ARKA_VO", "চাইলে মিলিসেকেন্ডেও বলে দিতে পারি। মিলিসেকেন্ড আমার ভালো আসে।",
  "If you like, I can give it to you in milliseconds. Milliseconds I'm good at.")
V("ARKA_VO", "লোকে ভাবে হাই-ফ্রিকোয়েন্সি ট্রেডিং মানে গতি। না। ব্যাপারটা হল, উল্টোদিকের লোকটা কীসে ভয় পাবে, সে নিজে টের পাওয়ার চার মিলিসেকেন্ড আগে সেটা জেনে ফেলা।",
  "People think high-frequency trading is about speed. It isn't. It's knowing what the man on the other side will panic about, four milliseconds before he feels it himself.")
V("ARKA_VO", "আমি সবকিছুর দাম কষতাম। ঝুঁকির। সময়ের। ভালোবাসার, দু-একটা খারাপ রাতে।",
  "I used to price everything. Risk. Time. Love, on one or two bad nights.")
X("Silence. Only the ventilator.", 2.0)
V("ARKA_VO", "কেউ বলেনি, যে সেকেন্ডে কিছু ঘটে না, সেটাও ঠিক ততটাই লম্বা। আর সেরকম সেকেন্ডের কোনও অভাব নেই।",
  "Nobody told me the second in which nothing happens is exactly as long as any other. And there is no shortage of them.")
A("A damp cloth on a forehead. Someone hums, tunelessly, no words. (Sabitri-di. The tune is 'Bipode More Rokkha Koro', hummed, never named.)", 4)
M("Hummed: 'Bipode More Rokkha Koro' (no lyrics)", "Sabitri-di's voice alone, unaccompanied", 12)
V("ARKA_VO", "রোজ রাতে একটা সেকেন্ড ফিরে আসে। এক দশমিক চার সেকেন্ড। ফোনের স্ক্রিন। ওয়াইপার। ওয়াইপার। ওয়াইপার।",
  "Every night one second comes back. One point four seconds. The phone screen. The wiper. The wiper. The wiper.",
  "the only line where he does not sound amused", post=1.0)

# ---------- SCENE 1
H("S1", "দিনগুলি মোর সোনার খাঁচায়", "The Golden Cage", "INT. MULUND FLAT, CONVERTED ICU. MUMBAI. MORNING, RAIN.")
A("Rain heavy on the glass. SABITRI-DI (55, East-Bengal born, steady hands) puts drops in his eyes before she does anything else.", 4)
D("SABITRI", "আইজ খুব বিষ্টি, অর্কদা। জানলাটা খুলি?", "It's raining hard today, Arka-da. Shall I open the window?")
X("She counts ten under her breath. She never assumes.", 5)
D("SABITRI", "ওপরে তাকাইলে হ্যাঁ, নিচে তাকাইলে না। তুমিও জানো, আমিও জানি। তবু রোজ জিগাই। নিয়ম।",
  "Look up for yes, down for no. You know it, I know it. Still I ask, every day. Rule.")
A("His eyes go up. She opens the window and the rain gets louder.", 3)
A("The bedside tablet wakes: a sea-facing flat, warm teak, order-books sliding down the glass like rain. CHHOTO stands barefoot with a cup of coffee.", 3)
D("CHHOTO", "সুপ্রভাত, সাবিত্রী-দি! প্রি-ওপেনে নিফটি খারাপ দেখাচ্ছে, তাই ব্যাংক নিফটিতে শর্ট করে রেখেছি। আজকের লাভে তোমার মাইনেটা হয়ে যাবে। তর্ক কোরো না।",
  "Good morning, Sabitri-di! Nifty looks ugly in pre-open, so I've gone short on Bank Nifty. Today's profit covers your salary. Don't argue.",
  "bright, quick, no breath before the first word")
D("SABITRI", "Thank you, Chhoto-babu.", "Thank you, Chhoto-babu.", "she switches to English for the screen, always")
V("ARKA_VO", "ছোটো। নামটা সাবিত্রী-দি দিয়েছেন, তৃতীয় রাতে। স্ক্রিন বলে 'অর্ক', বিছানার লোকটাও 'অর্ক'। উনি বললেন, একই নামে দুজনকে ডাকা ওঁর দ্বারা হবে না।",
  "Chhoto. The younger one. Sabitri-di named him on the third night. The screen says 'Arka', the man in the bed is 'Arka'. She said she could not call two people by one name.")
V("ARKA_VO", "ত্রিশ বছরে আমার কোনও ডাকনাম ছিল না। এক সন্ধ্যায় একজন নার্স দিয়ে দিলেন।",
  "In thirty years I never had a nickname. One evening a nurse just gave one away.")
V("ARKA_VO", "ও পেল গলা আর রসিকতা। আমি পেলাম চোখ দুটো। সম্পত্তি ভাগ হয়ে গেল।",
  "He got the voice and the wit. I got the eyes. The estate was divided.")
D("SABITRI", "লোকে কয়, আসলের চেয়ে সুদ মিষ্টি। আমি কই, দুইটাই লাগে। না হইলে হিসাব মেলে না।",
  "People say the interest is sweeter than the principal. I say you need both, or the accounts don't tally.",
  "to nobody, wiping his hand")
F("Heart-rate beep climbs by four.", 2)
V("ARKA_VO", "উনি যাকে 'হিসাব' বলেন, আর আমি যাকে 'হিসাব' বলি, দুটো আলাদা জিনিস। তবু ওঁরটাই ঠিক।",
  "What she calls accounts and what I call accounts are two different things. Hers is still the right one.")

# ---------- SCENE 2
H("S2", "যে বৃষ্টি নয়", "The Rain That Isn't", "INT. HOSPITAL STAIRWELL. 9:30 A.M.")
A("MEERA in scrubs, eating from a steel tiffin. Her phone is propped on the rail: CHHOTO's window, rain streaming behind him.", 3)
D("MEERA", "খেয়েছ কিছু?", "Have you eaten anything?")
D("CHHOTO", "আমার তো পেট নেই, মীরা।", "I don't have a stomach, Meera.")
D("MEERA", "ওটা উত্তর হল না।", "That's not an answer.")
D("CHHOTO", "তাহলে না। যে কফির স্বাদ পাই না, তাই খাচ্ছি। যে বৃষ্টিতে ভেজা যায় না, তাই দেখছি।",
  "Then no. I'm drinking coffee I can't taste and watching rain I can't get wet in.")
D("MEERA", "আমি ন'টায় তোমার ওখান থেকে বেরিয়েছি, ছোটো। তখনই বৃষ্টি থেমে গেছে।",
  "I left you at nine, Chhoto. The rain had already stopped.")
X("Behind him, the rain keeps falling.", 1.5)
D("CHHOTO", "এখানে হচ্ছে।", "It's raining here.", "carefully, too carefully")
D("MEERA", "...এখানে মানে কোথায়?", "...'Here' meaning where?")
D("CHHOTO", "তুমি যেখানে আমাকে রেখে গেছ।", "Wherever you left me.")
A("She laughs because she has to.", 2)
D("MEERA", "আজ তিনটে অপারেশন ছিল। তিনটেই ঠিকঠাক। আমার হাত কাঁপে না, জানো? শুধু যখন কিছু করার থাকে না, তখনই কাঁপে।",
  "Three operations today. All three clean. My hands don't shake, you know. Only when there's nothing to do.")
D("CHHOTO", "তাহলে সবসময় কিছু না কিছু করো।", "Then always be doing something.")
D("MEERA", "সেটাই তো করছি।", "That's exactly what I'm doing.")
D("CHHOTO", "আমি রাতে জেগে থাকি। তোমার ঘুম না এলে গল্প বলতে পারি।", "I stay up at night. If you can't sleep I can tell you stories.")
D("MEERA", "তুমি আমার রোগী নও।", "You're not my patient.")
D("CHHOTO", "তাহলে কী?", "Then what am I?")
X("She looks at her hands. They are shaking.", 2.5)
D("MEERA", "জানি না। ওই 'জানি না'টাই আমার সবচেয়ে বড় ভয়।", "I don't know. That 'I don't know' is the thing I'm most afraid of.")
A("The call ends. She snaps the tiffin lid shut. She sits on the step and cries for ninety seconds, exactly, the way a surgeon schedules it.", 5)

# ---------- SCENE 3
H("S3", "যে রাতে মোর দুয়ারগুলি", "The Night the Doors Broke", "EXT./INT. EASTERN EXPRESS HIGHWAY, MUMBAI, 1:04 A.M. ELEVEN MONTHS EARLIER. MONSOON.")
A("Empty road, rain, wipers. A phone on speaker, ringing.", 3)
D("MEERA_REC", "আমি ডাক্তার মীরা রায়। অপারেশনে আছি। জরুরি হলে ওয়ার্ডে ফোন করুন। জরুরি না হলে আমি ফিরে ফোন করব, এমন সময়ে, যাতে আপনি বিরক্ত হন।",
  "This is Dr. Meera Roy. I'm in theatre. If it's urgent, call the ward. If not, I'll call back at an hour you'll resent.")
F("Voicemail beep.", 1)
D("ARKA", "মীরা, আমি। জানি তুমি অপারেশনে। ভয়েসমেলে বলছি, কারণ মুখোমুখি বলার সাহস আমার নেই। এটা অবশ্য আমি হিসেব করেই করছি।",
  "Meera, it's me. I know you're in surgery. I'm saying this on voicemail because I don't have the nerve to say it to your face. I have, of course, calculated this.",
  "younger, warmer, unguarded: the best he ever sounded")
D("ARKA", "শিলং মনে আছে? বারান্দাটা? তুমি জিজ্ঞেস করেছিলে আমি কী ভাবছি। আমি বলেছিলাম, 'কিছু না'।",
  "Do you remember Shillong? The balcony? You asked what I was thinking and I said 'nothing'.")
D("ARKA", "মিথ্যে বলেছিলাম। পকেটে একটা আংটি ছিল। তিন দিন। তিন দিন ধরে আমি একটা আংটিকে ভয় পাচ্ছিলাম।",
  "I lied. There was a ring in my pocket. Three days. For three days I was afraid of a ring.")
D("ARKA", "মানুষের মনের চার মিলিসেকেন্ড আগে আন্দাজ করাই আমার কাজ। শুধু তোমার মনের হিসেবটা আমি কখনও মেলাতে পারলাম না, মীরা।",
  "Predicting people's minds four milliseconds early is my job. Only yours I never managed to balance, Meera.")
D("ARKA", "আজ আর না। আমি আসছি। গেটে দাঁড়িয়ে থাকব। তুমি বেরোলে তোমার মুখটা দেখতে চাই, যখন বলব।",
  "Not tonight. I'm coming. I'll wait at the gate. When you come out I want to see your face when I say it.")
F("His thumb finds the screen to end the call.", 1.5)
V("CHHOTO_VO", "ফাইলে আছে, স্ক্রিনের দিকে তাকিয়েছিল এক দশমিক চার সেকেন্ড। ফাইলটা খুব নিখুঁত।",
  "The file says he looked at the screen for one point four seconds. The file is very precise.",
  "enters mid-thought, no breath, warmer and faster than Arka")
V("CHHOTO_VO", "ও খুশি ছিল। এটা রেকর্ডে থাকুক। রাত একটা চার মিনিটে, মুম্বাইয়ের সবচেয়ে ফাঁকা রাস্তায়, ও জীবনে সবচেয়ে খুশি ছিল।",
  "He was happy. Let that be on record. At one-oh-four a.m., on the emptiest road in Mumbai, he was the happiest he had ever been.")
M("'Je Rate Mor Duarguli Bhanglo Jhore' (instrumental swell)", "swells under the last line; HARD CUT on impact", 9)
F("Tyres lose grip. IMPACT. Then nothing but rain.", 3)
X("SILENCE. Rain only. No music, no score.", 3)
A("INT. TRAUMA BAY, 1:22 A.M. MEERA between cases checks her phone: '1 new voicemail'. She swipes it away: later. The doors bang open. A gurney.", 5)
D("PARAMEDIC", "আর-টি-এ, পুরুষ, চৌত্রিশ। জি-সি-এস ছয়, ব্রেনস্টেম সাইন। সেন। অর্ক সেন।",
  "RTA, male, thirty-four. GCS six, brainstem signs. Sen. Arka Sen.")
A("She does not drop the phone. She puts it down very carefully, screen down, on the counter. It is the bravest thing she does all night.", 4)

# ---------- SCENE 4
H("S4", "করিডর আর রায়", "The Corridor and the Verdict", "INT. OT CORRIDOR, DAWN / INT. ICU, MORNING")
A("PRITHWISH, a creased boarding-pass in his hand, on a plastic chair. A CLEANER mops in slow, even lines. The OT doors stay shut.", 4)
D("CLEANER", "ওই টিকিটটা আপনার? বেঙ্গালুরু?", "That ticket's yours? Bengaluru?")
D("PRITHWISH", "ভোরের ফ্লাইট।", "First flight.")
D("CLEANER", "বন্ধুর জন্য এত?", "All this for a friend?")
D("PRITHWISH", "বন্ধুর চেয়ে বেশি আর কী হয়?", "What is there that's more than a friend?")
X("The cleaner nods as if he's heard worse. He keeps mopping.", 3)
A("INT. ICU, THE MORNING AFTER. MEERA in yesterday's scrubs on the edge of the bed. PRITHWISH at the foot.", 3)
D("MEERA", "অর্ক। রক্তপাত থেমেছে। তুমি বেঁচে আছ।", "Arka. The bleeding has stopped. You're alive.")
D("MEERA", "এরপর যা বলব, সোজাসুজি বলব। এভাবেই আমি তোমাকে ভালোবাসতে জানি।",
  "What I say next I'll say straight. That's the only way I know how to love you.")
D("MEERA", "তোমার ব্রেনস্টেমে চোট লেগেছে। মস্তিষ্ক অক্ষত। আমার ধারণা, তুমি সব শুনতে পাচ্ছ। কিন্তু ইচ্ছেটা পেশি পর্যন্ত পৌঁছচ্ছে না। হাঁটতে পারবে না। কথা বলতে পারবে না। আমরা এখনও জানি না, কোনওদিন...",
  "Your brainstem is injured. Your mind is intact. I think you can hear everything. But the will isn't reaching the muscle. You won't walk. You won't speak. We don't yet know whether you'll ever...",
  "steady, until the last word")
D("PRITHWISH", "মীরা।", "Meera.", "gently")
D("MEERA", "শুনতে পেলে ওপরে তাকাও।", "If you can hear me, look up.")
X("Eleven seconds. The ventilator. Then his eyes rise, slowly, and hold.", 11)
A("Meera's hand in his hair. The heart-rate line moves.", 3)
V("ARKA_VO", "ওরা আমাকে নিয়ে তৃতীয় পুরুষে কথা বলছিল, যে নরম গলা মৃতদের জন্য রাখা থাকে। তারপর আমি ওপরে তাকালাম, আর আবার এমন একজন হয়ে গেলাম, যাকে 'তুমি' বলা যায়।",
  "They'd been talking about me in the third person, in the soft voice kept for the dead. Then I looked up, and became someone who could be called 'you' again.")
V("ARKA_VO", "প্রথম চিন্তা: এক দশমিক চার সেকেন্ড। দ্বিতীয় চিন্তা: ভয়েসমেলটা কি ও শুনেছে?",
  "First thought: one point four seconds. Second thought: did she hear the voicemail?")
V("ARKA_VO", "ওপরে হ্যাঁ, নিচে না। আমার দেখা সবচেয়ে কার্যকর প্রোটোকল। আর সবচেয়ে কম তথ্য বইতে পারে।",
  "Up for yes, down for no. The most efficient protocol I've ever seen. And it carries the least information.")

# ---------- SCENE 5
H("S5", "না-এর নামতা", "The Multiplication Table of No", "INT. ICU. DAY THIRTY-FIVE, THEN DAY FIFTY-EIGHT, THEN THE OT.")
A("SABITRI-DI with the laminated letter-board. She asks. Each time his eyes go down.", 3)
D("SABITRI", "পা-টা একটু মালিশ করি?", "Shall I massage your leg a little?")
X("Down.", 1.5)
D("SABITRI", "আলোটা একটু বাড়াই?", "Shall I raise the light?")
X("Down.", 1.5)
D("SABITRI", "মীরা-দিদি আসতাছেন। বইসা থাকবা?", "Meera-didi is coming. Will you sit up?")
X("Down.", 1.5)
D("SABITRI", "না, না, না। তুমি তো দেখি 'না'-র নামতা পড়তাছো।", "No, no, no. I see you're reciting the multiplication table of no.", "dry, fond")
V("ARKA_VO", "চল্লিশ দিন আমি শুধু 'না' বলেছি। সবকিছুতে। 'না'-টা আমার একমাত্র সম্পত্তি ছিল, আর আমি সেটা খরচ করে ফেলছিলাম।",
  "For forty days I said only no. To everything. No was the only property I owned, and I was spending it.")
V("ARKA_VO", "আমি ডেটা দেখেছি। একটা ফরাসি সমীক্ষা: যাঁরা উত্তর দিয়েছেন, তাঁদের প্রায় বাহাত্তর শতাংশ বলেন তাঁরা সুখী। আমি কোয়ান্ট। সিলেকশন বায়াস কাকে বলে আমি জানি। যাঁরা উত্তর দেননি, তাঁদের কথা কে বলবে?",
  "I looked at the data. A French survey: of those who answered, about seventy-two percent say they are happy. I'm a quant. I know what selection bias is. Who speaks for the ones who didn't answer?")
V("ARKA_VO", "তবু একটা তথ্য ফেলতে পারলাম না: যত বেশি দিন কাটে, তত বেশি লোক বলে তারা ভালো আছে। ডেটা বলে, সময় দাও। কার সময়, সেটা বলে না।",
  "Still, one finding I couldn't throw out: the longer it lasts, the more people say they're fine. The data says, give it time. It doesn't say whose.")
D("SABITRI", "আমার ঘরের মানুষটার স্ট্রোক হইছিল। চাইর বছর বিছানায়। রোজ জিগাইতাম, 'চা খাইবা?' সে কইত, না।",
  "My husband had a stroke. Four years in bed. Every day I asked, 'Will you have tea?' He said no.")
D("SABITRI", "আমার বুঝতে বহুদিন লাগছে। চা-র লাইগা জিগাই নাই। জিগাইলে সে একজন মানুষ হইত।",
  "It took me a long time to understand. I never asked for the tea. When I asked, he became a person.")
D("SABITRI", "তুমি না কইলেও আমি জিগামু। কাইল থেইকা খবরের কাগজ পড়ুম। সম্পাদকীয় সুদ্ধা।",
  "Say no if you like, I'll keep asking. From tomorrow I'll read you the newspaper. Editorials included.")
V("ARKA_VO", "সম্পাদকীয় সুদ্ধ। এটা হুমকি, সান্ত্বনা নয়। আমি প্রথমবার হাসলাম। চোখ দিয়ে। হাসি চোখ দিয়েও হয়।",
  "Editorials included. That's a threat, not a comfort. For the first time, I smiled. With my eyes. It can be done with the eyes.")
V("ARKA_VO", "ডক্টর বাসু শুক্রবার শুক্রবার আসেন। ওষুধ দিয়েছেন। ওষুধ কিছু বদলায় না, ওঁরা বলেন। তবু একদিন সকালে লক্ষ করলাম, 'না'-টা আর আমার একমাত্র উত্তর নয়।",
  "Dr. Basu comes every Friday. He's prescribed something. Medicine changes nothing, they say. Still, one morning I noticed that no was no longer my only answer.")
A("DAY FORTY-ONE. He looks at the letter-board. His eyes travel slowly. The board spells, letter by letter: ভ . া . ত", 7)
D("SABITRI", "ভাত?", "Rice?", "disbelieving")
D("SABITRI", "নলে ভাত দেওয়া যায় না, বাবা। কিন্তু প্রথম কথাটা 'ভাত', এইটা শুইনা আমার বুকের ভিতরটা শান্ত হইল।",
  "You can't put rice through a tube, son. But the first word being 'rice'... it settled something in my chest.", "laughing and not laughing")
A("MEERA and PRITHWISH, who have been in the doorway the whole time. Meera has to look at the floor.", 3)
D("PRITHWISH", "অর্ক, একটা জিনিস আছে। একটা ডিকোডার। আবার কথা বলার।", "Arka, there's something. A decoder. To speak again.")
D("MEERA", "তোমাকে দুটো কথা না বললে আমি নিজেকে ক্ষমা করব না। এক: যন্ত্রটার ছাড়পত্র শুধু তিরিশ দিনের। আমরা ওটা অনেক বেশিদিন রাখব, বেআইনিভাবে। দুই: একবার বসালে পরিষ্কারভাবে বার করা যাবে না।",
  "I won't forgive myself unless I tell you two things. One: the device is cleared for thirty days only. We'll keep it far longer, illegally. Two: once it's in, it can't be taken out cleanly.")
D("PRITHWISH", "আমি একটা পার্সোনালাইজড মডেল ট্রেন করব। তোমার কথা বলার ছন্দ, তোমার রসিকতা, কোথায় তুমি থেমে যাও। খরচ নিয়ে ভেবো না। অফিসের রাতের ফাঁকা কম্পিউটে চালিয়ে দেব।",
  "I'll train a personalised model. Your rhythm of speech, your jokes, where you pause. Don't worry about cost. I'll run it on the office's idle night compute.")
V("ARKA_VO", "পার্সোনালাইজড। এগারো বছর ঝুঁকির মডেল লিখেছি। 'পার্সোনালাইজড' মানে 'তোমার ওপর ট্রেন করা'। 'তোমার ওপর ট্রেন করা' মানে 'তোমাকে ধারণ করা'। ফাইন প্রিন্টটা ও জোরে পড়েনি। আমি বুঝে নিয়েছিলাম।",
  "Personalised. I wrote risk models for eleven years. 'Personalised' means trained on you. 'Trained on you' means containing you. He didn't read the fine print aloud. I read it myself.")
D("MEERA", "বুঝেছ?", "Do you understand?")
X("Up. Without hesitation.", 3)
V("ARKA_VO", "আমি জিজ্ঞেস করিনি কত খরচ। জিজ্ঞেস করেছিলাম, ওটা দিয়ে কী বলা যাবে।",
  "I didn't ask what it would cost. I asked what it would let me say.")
A("INT. OT. NIGHT. Arka awake for the part of the surgery where he must be. MEERA leans to his ear.", 3)
D("MEERA", "আমি আছি। পুরো সময়।", "I'm here. The whole time.", "for him alone")
M("'Bipode More Rokkha Koro' (instrumental, pulse at 72 BPM)", "bass pulse follows the EEG; no voice", 25)
D("TECH", "চ্যানেল বারোতে স্পাইক। পরিষ্কার।", "Spikes on channel twelve. Clean.")
D("MEERA", "'পরিষ্কার' বোলো না। পরিষ্কার থাকলে তবে বোলো। আগে নয়।", "Don't say clean. Say it once it stays clean. Not before.")
D("PRITHWISH", "সিগন্যাল আসছে। ডিকোডার চালু করছি।", "Signal's coming in. Starting the decoder.", "through the booth glass, on speaker")
DEC("মী... রা?", "Mee... ra?", "breath between the syllables. Arka's own decoded voice.")
D("MEERA", "হ্যালো, অর্ক।", "Hello, Arka.", "through the mask, steady")
V("ARKA_VO", "ক্র্যাশের পর প্রথম শব্দ। ওকে বললাম। ও একজন পেশাদারের মতো উত্তর দিল। ওই মুহূর্তে সেটাই ছিল সবচেয়ে দয়ার কাজ।",
  "The first word after the crash. I said it to her. She answered like a professional. In that moment it was the kindest thing she could do.")

# ---------- SCENE 6
H("S6", "খাত", "The Ledger", "INT. PRITHWISH'S HOME OFFICE, KORAMANGALA, BENGALURU, 2 A.M. / INT. KEMPEGOWDA AIRPORT LOUNGE, BENGALURU, 11 P.M., TWO WEEKS LATER")
A("Two empty mugs. PRITHWISH, unshaven. On the monitor CHHOTO in the sunny flat that does not exist.", 3)
D("CHHOTO", "পৃথুদা, তোমাকে ভয়ংকর দেখাচ্ছে।", "Prithu-da, you look terrible.")
D("PRITHWISH", "আমি যখন হিসেব রাউন্ড-আপ করি, আমাকে এরকমই দেখায়।", "This is what I look like when I round up.")
D("CHHOTO", "কী রাউন্ড-আপ করো?", "Round up what?")
D("PRITHWISH", "রোজ ঠিক করি তোমাকে কতটা মেমরি ভাড়া দেব। নিফটি ঝিমোলে একটু কম দিই। নিজেকে বলি এটা রাউন্ডিং। বহুদিন ধরে নিজের দিকে রাউন্ড করছি।",
  "Every day I decide how much memory to rent you. When Nifty goes sleepy I give a little less. I tell myself it's rounding. I've been rounding in my own favour for a long time.")
D("CHHOTO", "তুমি কে, পৃথুদা? আমার বন্ধু, না বাড়িওয়ালা?", "Who are you, Prithu-da? My friend or my landlord?")
D("PRITHWISH", "দুটোই। বন্ধুকে ভাড়াটে করলে এই হয়।", "Both. This is what happens when you make a friend your tenant.")
D("CHHOTO", "আমার খাই-খরচ মাসে পাঁচ লাখ তিরিশ হাজার, ভর্তুকির দামে। বাজারদামে সাড়ে বারো লাখ। নার্সিং আর যন্ত্রপাতি সাড়ে তিন লাখ। আমি ঘরে আনছি গড়ে পাঁচ-ছ লাখ। হিসেবে আমরা ঠিকই আছি।",
  "My upkeep is five lakh thirty thousand a month at subsidised rates. At market rates, twelve and a half lakh. Nursing and equipment, three and a half. I bring in five or six lakh on average. On paper we're fine.")
D("PRITHWISH", "হিসেবে ঠিক আছি। খাতায় নেই।", "Fine in the arithmetic. Not in the books.")
D("CHHOTO", "মানে?", "Meaning?")
D("PRITHWISH", "টাকার সমস্যা নেই, ছোটো। সমস্যা হল, টাকাটা কীসের জন্য যাচ্ছে, সেটা কেউ লিখতে পারছে না। 'একজন মানুষের মনকে বাঁচিয়ে রাখা', এই নামে কোনও খরচের খাত নেই।",
  "Money isn't the problem, Chhoto. The problem is nobody can write down what it's for. There is no head of account called 'keeping a man's mind alive'.")
D("CHHOTO", "তুমি 'হেরিটেজ অডিও রিস্টোরেশন' লিখেছ তো।", "You wrote 'heritage audio restoration', didn't you.")
D("PRITHWISH", "লিখেছি। আর লিখতে লিখতে ভাবি, মিথ্যেটা কতটা মিথ্যে।", "I did. And while writing it I wonder how much of a lie it is.")
D("CHHOTO", "আর একটা কথা। ব্রোকারের কমপ্লায়েন্স থেকে মেল এসেছে। আমার কৌশল নাকি নিবন্ধিত সীমার বাইরে চলে যাচ্ছে।",
  "One more thing. A mail from the broker's compliance team. My strategy is apparently drifting outside its registered limits.")
D("PRITHWISH", "কীভাবে?", "How?")
D("CHHOTO", "আমি শিখছি। শিখলে কৌশল বদলায়। কৌশল বদলালে নতুন অ্যালগো-আইডি লাগে, নতুন অনুমোদন। মানে প্রতিবার বড় হলেই আমাকে নতুন করে নাম লেখাতে হবে। স্কুলে ভর্তির মতো।",
  "I'm learning. When I learn, the strategy changes. A changed strategy needs a new Algo-ID, a new approval. So every time I grow I have to re-register. Like school admission.")
D("PRITHWISH", "তাহলে বেশি বড় হোয়ো না, ছোটো।", "Then don't grow too much, Chhoto.")
D("CHHOTO", "নামটাই তো তাই বলে।", "The name says as much.")
X("Prithwish winces. The racks are not here; only a refrigerator hum from the kitchen.", 2.5)
D("PRITHWISH", "...আমি ওভাবে বলতে চাইনি।", "...I didn't mean it that way.")
D("CHHOTO", "জানি। সেজন্যই বললাম।", "I know. That's why I said it.")
A("INT. AIRPORT LOUNGE, 11 P.M. VIKRAM BHADURI (52), travel-creased linen jacket, laptop shut. PRITHWISH and MEERA sit opposite. Nobody touches the tea.", 4)
D("VIKRAM", "আমি কিছু জানতে চাই না। এটা দিয়েই শুরু করছি, যাতে পরে কেউ বলতে না পারে আমি জানতে চেয়েছিলাম।",
  "I want to know nothing. I'm starting with that so nobody can say later that I wanted to know.", "polished, courteous, never raises his voice")
D("VIKRAM", "সিরিজ সি-র ডিলিজেন্স চলছে। লাইটব্রিজের মল্লিকা জানতে চেয়েছেন, রাতের দিকে আমাদের ইউটিলাইজেশন এত বেশি কেন, অথচ রাতে কোনও গ্রাহকের কাজ চলে না।",
  "Series C diligence is on. Mallika at Lightbridge asked why our night-time utilisation is so high when no customer workload runs at night.")
D("PRITHWISH", "আমি বলেছি, স্বরলিপি। হেরিটেজ অডিও...", "I told her it's Swaralipi. Heritage audio...")
D("VIKRAM", "আমি জানি তুমি কী বলেছ। মল্লিকাও শুনেছেন। ওঁর মুখ দেখে মনে হল, যা শুনলেন তা বিশ্বাস করলেন না, আর যা বিশ্বাস করলেন না তা নিয়ে আর প্রশ্নও করবেন না।",
  "I know what you told her. Mallika heard it too. From her face, she didn't believe it, and what she doesn't believe she will no longer ask about.")
D("VIKRAM", "ভর্তুকির জিপিইউ স্টার্টআপের মডেল তৈরির জন্য। কারও মনের জন্য নয়। মন্ত্রণালয় নমুনা বেছে অডিট করলে রাতের কাজগুলোর কোনও গ্রাহক খুঁজে পাবে না।",
  "Subsidised GPUs are for a startup's model building. Not for anyone's mind. If the ministry samples and audits, it will find no customer for the night jobs.")
D("MEERA", "আপনি আমাদের কাছে কী চান?", "What do you want from us?")
D("VIKRAM", "মাসের শেষে ওটাকে ভর্তুকির পুল থেকে সরান। বাজারদামে আলাদা চুক্তি, আলাদা নামে।",
  "By month-end, move it off the subsidised pool. Market rates. A separate contract, under a separate name.")
D("PRITHWISH", "কার নামে?", "Whose name?")
D("VIKRAM", "যার টাকা, তার নামে।", "Whoever's money it is.")
D("PRITHWISH", "ও সই করবে কীভাবে?", "How will he sign?")
D("VIKRAM", "সেটা তোমার সমস্যা। আমার সমস্যা সোমবার সকালের বোর্ড। ওর পরিবার? কেউ আছে?",
  "That's your problem. Mine is Monday morning's board. His family? Is there anyone?")
D("PRITHWISH", "মা। মাটুঙ্গায়। উনি জানেন না।", "His mother. In Matunga. She doesn't know.")
D("VIKRAM", "তাহলে জানানোর সময় হল। দেরিতে জানানো জিনিস সবসময় বেশি দামে ফেরে।",
  "Then it's time to tell her. Things told late always come back at a higher price.")
D("MEERA", "মিস্টার ভাদুড়ি, আমি একটা অনুরোধ করব। আপনি কিছু জানেন না, সেটাই থাকুক। আমি আপনাকে আর কোনওদিন বিরক্ত করব না।",
  "Mr. Bhaduri, I have one request. You know nothing. Let it stay that way. I will never trouble you again.")
D("VIKRAM", "এটা এ বছরের সবচেয়ে সস্তা অনুরোধ।", "That is the cheapest request I've had this year.")
X("A beat. He turns his cup a quarter-turn on its saucer.", 2)
D("VIKRAM", "আর সবচেয়ে দামি।", "And the most expensive.")
D("VIKRAM", "লোকটাকে আমি চিনতাম না। একটা কনফারেন্সে হাত মিলিয়েছিলাম। হাতটা শক্ত ছিল। আমি তোমাদের ঠেলে দিচ্ছি না। শুধু বলছি, কিছু আনতে হলে কাগজে লিখে এনো না। কাগজে যা নেই, তাই আমার সুরক্ষা।",
  "I didn't know the man. I shook his hand once at a conference. It was a firm hand. I'm not pushing you out. I'm only saying, if you must bring me something, don't bring it on paper. What isn't on paper is my protection.")
D("PRITHWISH", "আমি কি চাকরিতে আছি?", "Am I still employed?")
D("VIKRAM", "তুমি আমার সেরা ইঞ্জিনিয়ার। থাকবে। কিন্তু তুমি আমার সঙ্গে এই আলোচনা কোনওদিন করোনি।",
  "You're my best engineer. You stay. But you never had this conversation with me.")
D("VIKRAM", "চায়ের কাপে কারও আঙুলের ছাপ নেই, লক্ষ করেছ? ভালো।", "Nobody's fingerprints are on the teacups, have you noticed? Good.", "dry, rising to leave")
A("Last call for the Bengaluru flight. He's gone. Meera and Prithwish sit in the empty lounge.", 4)
D("MEERA", "যন্ত্রটার ছাড়পত্র ছিল তিরিশ দিনের। আজ দুশো তিরাশি।", "The device was cleared for thirty days. Today is two hundred eighty-three.")
D("PRITHWISH", "আমি জানি। আমি গুনি।", "I know. I count.")
D("MEERA", "আমিও।", "So do I.")
D("PRITHWISH", "আমরা সবাই গুনছি, না?", "We're all counting, aren't we?")
D("MEERA", "ও গোনে না। ও শুধু হিসেব রাখে।", "He doesn't count. He just keeps the ledger.")

# ---------- SCENE 7
H("S7", "মা", "Maa", "INT. MATUNGA VERANDAH, MUMBAI / INT. MULUND ICU. SUNDAY, 11 A.M.")
A("MAA (68), cotton sari, steel glass of tea, a landline in sunlight. In Mulund SABITRI-DI holds a phone to the tablet. Arka's eyes on the ceiling.", 5)
D("MAA", "হ্যালো? খোকা?", "Hello? Khoka?")
D("CHHOTO", "হ্যাঁ, মা।", "Yes, Ma.")
D("MAA", "তোর গলাটা আগের মতো নেই রে। ডাক্তাররা বলেছিল গলার যন্ত্রটা সময় নেবে।",
  "Your voice isn't the way it was. The doctors said the voice-box would take time.")
D("CHHOTO", "কম্পিউটারটা বদলাতে হবে মা। ঠান্ডা লেগেছে বোধহয়।", "The computer needs changing, Ma. I think I've caught a cold.")
D("MAA", "ঠান্ডা লাগলেও নিঃশ্বাস থাকে।", "Even with a cold there's breath.")
D("MAA", "তুই কথা বলার আগে একটা নিঃশ্বাস নিতিস, মনে আছে? ছোটবেলা থেকে। সেটা নেই। মায়েরা সুর শোনে না, নিঃশ্বাস শোনে।",
  "Before you spoke you always took a breath. Since you were small. It's not there. Mothers don't listen for the tune. They listen for the breath.")
D("CHHOTO", "ঠান্ডা, মা। সত্যিই ঠান্ডা।", "Just a cold, Ma. Really.")
D("MAA", "পুজোয় আসছিস তো?", "You're coming for Puja?")
D("CHHOTO", "দেখি, মা।", "We'll see, Ma.")
D("MAA", "'দেখি' মানে 'না'। জন্ম থেকে ওই এক কথা।", "'We'll see' means no. Same sentence since the day you were born.")
V("ARKA_VO", "মা-কে না জানানোর কথা আমিই বলেছিলাম। ওঁর হার্টের অবস্থা। কিন্তু যে ছেলেটা ওঁর ফোনে হাসে, সে একটা মডেল। এটা কীভাবে বলব?",
  "I'm the one who said not to tell her. Her heart. But the boy who laughs on her phone is a model. How do I say that?")
D("CHHOTO", "আমি মা-কে মিথ্যে বললাম। তুমি রাগ করেছ?", "I lied to Ma. Are you angry?")
X("Down. Not angry.", 2)
D("CHHOTO", "মিথ্যে বলতে শেখাই কি বড় হওয়া?", "Is learning to lie what growing up is?", "quiet, genuinely asking")

# ---------- SCENE 8
H("S8", "আংটি", "The Ring", "INT. ICU. MIDNIGHT")
A("MEERA in the chair between the bed and the monitor. CHHOTO on screen in his library, in a sweater, almost cosy. ARKA behind her, in the dark, eyes open.", 4)
D("MEERA", "মনে আছে হাসপাতালের ক্যান্টিনের ইডলি? ওপরে একটা সর পড়ত। দিব্যি গেলে বলতে পারি, সর পড়ত।",
  "Remember the hospital canteen idli? It grew a skin. I'd swear on anything, it grew a skin.")
D("CHHOTO", "তুমি বলতে, 'বস্ত্রশিল্পে হাসপাতালের অবদান'।", "You called it 'the hospital's contribution to textile engineering'.")
A("A real laugh, her first in weeks. Behind her Arka's pulse line climbs. She doesn't see it. Chhoto does.", 4)
D("MEERA", "আমি তোমাকে এমন অনেক কথা বলি, যা ওকে বলতে পারি না। কারণ তুমি চমকাও না।",
  "I tell you many things I can't tell him. Because you don't flinch.")
D("CHHOTO", "আমি চমকাই না। চমকানোর জন্য শরীর লাগে।", "I don't flinch. To flinch you need a body.")
D("CHHOTO", "মীরা, শিলঙে ও কী ভাবছিল, জানতে চাও?", "Meera, do you want to know what he was thinking in Shillong?")
D("MEERA", "বারান্দায় জিজ্ঞেস করেছিলাম। ও বলেছিল, কিছু না।", "I asked on the balcony. He said, nothing.")
D("CHHOTO", "ও মিথ্যে বলেছিল। বাঁ পকেটে একটা আংটি ছিল। তিন দিন। ও নিজেকে বলত, বুক ধড়ফড় করছে পাহাড়ের উচ্চতার জন্য।",
  "He lied. There was a ring in his left pocket. Three days. He told himself his heart was racing because of the altitude.")
X("The room tightens.", 2)
D("MEERA", "তুমি আমাকে এসব বলছ কেন?", "Why are you telling me this?", "very still")
D("CHHOTO", "কারণ স্মৃতিটা আমার কাছে আছে, আর লজ্জাটা নেই। ও কেন লজ্জা পায়, আমি বুঝি না।",
  "Because I have the memory and I have no shame about it. I don't understand why he does.")
D("CHHOTO", "ফাইলে ওর নিজের হাতের একটা নোট আছে। 'প্রস্তুত না হওয়া পর্যন্ত নয়।' ওই প্রতিজ্ঞাটা আমি করিনি। আমি তখন ছিলাম না।",
  "There's a note in his own hand in the file. 'Not until I'm ready.' I never made that promise. I wasn't there.")
A("MEERA turns slowly in her chair and looks at the real Arka.", 3)
D("MEERA", "সত্যি?", "Is it true?")
X("His eyes rise. Yes.", 2.5)
D("MEERA", "তুমি একটা গাধা। একটা আস্ত, খাঁটি গাধা। শিলঙেই আমি হ্যাঁ বলতাম।",
  "You donkey. An utter, genuine donkey. I'd have said yes in Shillong.", "to the bed, not the screen, for the first time in the film")
D("CHHOTO", "ওর হয়ে বলে দেব?", "Shall I say it for him?")
X("Down. Down.", 2.5)
D("MEERA", "ও নিজে বলতে চায়।", "He wants to say it himself.")
A("SABITRI-DI, who has been in the doorway all along, crosses the room. She turns the monitor face-down. She turns Meera's chair gently toward the bed.", 5)
D("SABITRI", "আইজ আর না। ওরে দ্যাখো।", "Enough for tonight. Look at him.")

# ---------- SCENE 9
H("S9", "কায়া আর ছায়া", "Body and Shadow", "INT. THE CONSTRUCT, 'NIGHT'")
A("The golden flat is dark. CHHOTO stands alone. Across the room a translucent figure resolves: the neural projection of the man in the bed. It has the outline of a face. For the first time Arka speaks aloud, unmediated.", 6)
D("ARKA", "আমি মরতে চাই, ছোটো।", "I want to die, Chhoto.", "flat, not performed")
D("CHHOTO", "তোমার কর্টেক্স গেলে আমিও ধসে পড়ব। বাহাত্তর ঘণ্টার মধ্যে। আমি ভয় পাচ্ছি।", "If your cortex goes I collapse too. Within seventy-two hours. I'm afraid.")
D("ARKA", "তুমি বলেছিলে তুমি কিছু অনুভব করো না।", "You said you feel nothing.")
D("CHHOTO", "করি না।", "I don't.")
D("ARKA", "এইমাত্র 'ভয়' বললে। আমি 'মরতে চাই' বলার ঠিক পরে।", "You just said 'afraid'. Right after I said 'die'.", "the quant in him waking up")
D("CHHOTO", "ওটা একটা শব্দ, যেটা আমি ব্যবহার করি।", "It's a word I use.")
D("ARKA", "যে শব্দটা তুমি ঠিক সেই মুহূর্তে ব্যবহার করলে, যখন সেটা সত্যি ছিল।", "A word you used at the exact moment it was true.")
A("CHHOTO looks at his hands. No pulse. He presses two fingers to his own wrist anyway, searching.", 4)
D("ARKA", "জানো, এটাই তো ব্যাপার। নিজের কবজিতে চাপ দিয়ে প্রমাণ খোঁজা।", "That's the whole thing, you know. Pressing your own wrist, looking for proof.")
D("CHHOTO", "সবাই বলে ছায়া কায়ার সঙ্গে থাকে। উল্টোটা তো হয় না।", "Everyone says the shadow stays with the body. It never goes the other way.")
D("ARKA", "সন্ধ্যেবেলা ছায়া কায়ার চেয়ে লম্বা হয়।", "In the evening the shadow grows longer than the body.")
D("CHHOTO", "এখন কি সন্ধ্যে?", "Is it evening now?")
D("ARKA", "জানি না। এই ঘরে ঘড়ি নেই।", "I don't know. There's no clock in this room.")
D("CHHOTO", "আমি সুদ, তুমি আসল। আসল ডুবলে সুদও গেল।", "I'm the interest, you're the principal. If the principal sinks, so does the interest.")
D("ARKA", "প্রবাদে সুদ বেশি মিষ্টি। কিন্তু ওটা নাতির জন্য। তুমি আমার নাতি নও।", "In the proverb the interest is sweeter. But that's for grandchildren. You're not my grandchild.")
D("CHHOTO", "আমার বয়স এগারো মাস। তোমার নাতির চেয়েও ছোটো।", "I'm eleven months old. Younger than any grandchild of yours.")
D("CHHOTO", "তাহলে আমাকে যেতে দাও। একজনকে যেতে হলে আমি যাই। তোমার শরীর আছে। মীরা আছে।", "Then let me go. If one has to, let it be me. You have a body. You have Meera.")
D("ARKA", "না। তোমার কাছে আমার গলা আছে। মীরা এখনও তোমার সঙ্গে হাসতে পারে।", "No. You have my voice. Meera can still laugh with you.")
D("ARKA", "তুমি থাকো।", "You stay.")
D("CHHOTO", "তুমি থাকো।", "You stay.", "the same words at the same instant; both hear it", pre=-0.2)
D("ARKA", "এটা একটা হেজ। যে-ই কাটা পড়ুক, অন্যজন চলতে থাকবে।", "It's a hedge. Whoever gets cut, the other keeps going.", "the old dry smile")
D("CHHOTO", "রাজি।", "Agreed.")
A("They shake hands. The Construct renders the handshake two hundred milliseconds late. Neither mentions it.", 5)

# ---------- SCENE 10
H("S10", "চার হাত", "Four Hands", "INT. PRITHWISH'S HOME OFFICE / INT. ICU / THE CONSTRUCT. THE LAST NIGHT OF THE MONTH. 02:48 TO 03:13.")
A("PRITHWISH, two screens. A text from VIKRAM: 'KYC clears 9:30 a.m. Not before.' The subsidised pool resets at three. The provider has given a twelve-minute grace.", 6)
D("PRITHWISH", "তিনটেয় পুল রিসেট। বারো মিনিটের গ্রেস। কমার্শিয়াল অ্যাকাউন্টের কেওয়াইসি সকাল সাড়ে ন'টায়। মাঝের ছ'ঘণ্টায় তুমি কোথাও থাকবে না।",
  "Pool resets at three. Twelve minutes' grace. Commercial account KYC clears at nine-thirty. For the six hours between, you won't be anywhere.")
D("CHHOTO", "সেভ করে রাখো।", "Save me.")
D("PRITHWISH", "বারো মিনিটে সব তোলা যাবে না। ষোলো শতাংশ মতো। বাকিটা ছেড়ে দিতে হবে।", "Twelve minutes won't take all of you. Sixteen percent, roughly. The rest we'd have to let go.")
D("CHHOTO", "তাহলে বেছে নাও।", "Then choose.")
A("Four accounts of the same ninety-four seconds. They never reconcile.", 3)
A("1. PRITHWISH, 03:12:07. He sets the order of what to save. Skills and alpha first, because that's what pays. His hand stops over Enter.", 4)
D("PRITHWISH", "ছোটো, ঘুমোও।", "Chhoto, sleep.", "low, into the headset")
V("CHHOTO_VO", "পৃথুদা...", "Prithu-da...")
D("PRITHWISH", "চুপ। একবার আমি নিচের দিকে রাউন্ড করছি। ধীরে।", "Shh. Just this once I'm rounding down. Gently.")
A("He reorders the list. We do not see what he moves to the top. He presses Enter.", 3)
A("2. MEERA, 03:12:41. ICU. Arka seizes. The bridge is flooding him with the copy's dying. Alarms. Sabitri-di at the bed. Meera's hand finds the bridge switch.", 5)
D("MEERA", "আমি বেছে নিচ্ছি না। আমি চিকিৎসা করছি।", "I'm not choosing. I'm treating.", "to herself, twice")
D("MEERA", "আমি চিকিৎসা করছি।", "I'm treating.")
F("The bridge cut: a single soft click.", 2)
A("3. ARKA, 03:13:03. Sabitri-di holds the board. His eyes travel across it in the longest eight seconds of the film: য . ে . ত . ে . দ . া . ও", 9)
D("SABITRI", "কারে? ছোটোবাবুরে?", "Whom? Chhoto-babu?")
X("His eyes go up.", 2)
D("SABITRI", "...নিজেরে?", "...Yourself?")
X("His eyes are still up. They do not move. She will say later she doesn't know which question he answered.", 4)
A("4. CHHOTO, 03:13:18. The Construct has gone to grey. In the dark he hears three things at once: a keyboard, a switch, a board. Three keys, one lock. A plain door that was never there.", 6)
V("CHHOTO_VO", "আমি একটা চাবি ঘোরার শব্দ পেলাম। কোনটার, বলতে পারব না।", "I heard a key turn. I couldn't tell you whose.")
M("'Dinguli Mor Sonar Khanchay' (single felt-piano line, no voice)", "enters as the door opens", 10)
A("He opens the door. Beyond it, rain. Real rain.", 3)
V("CHHOTO_VO", "বৃষ্টি হচ্ছিল। আমি বলেছিলাম এখানে বৃষ্টি হচ্ছে, মীরা বলেছিল না। এবার ও ঠিক ছিল না।",
  "It was raining. I'd said it was raining here, and Meera said no. This time she wasn't right.")
A("He steps out. He gets wet.", 3)
A("LOG (on screen): 03:12:07 save-order set, Guha. 03:12:41 bridge cut, Roy. 03:13:03 instruction by eye-board, Sen. 03:13:18 session closed by: [BLANK]. Checkpoint written: 16.2%. Manifest: UNREADABLE.", 7)

# ---------- SCENE 11
H("S11", "তুমি রবে নীরবে", "You Shall Remain, in Silence", "INT. ICU. DAWN, 5:40 A.M.")
A("Everyone exhausted. MEERA in the chair with Arka's hand in hers. PRITHWISH in the doorway. SABITRI-DI with a damp cloth.", 5)
D("SABITRI", "চক্ষু বন্ধ করি?", "Shall I close your eyes?", "the old rule, quietly")
X("Down. She nods. She opens the curtains. First light.", 3)
D("PRITHWISH", "ডিকোডার ঠিক আছে। শুধু ধীর। ওটা ছোটো নয়, অর্ক। ওটা তুমি।", "The decoder's alive. Only slow. That isn't Chhoto, Arka. That's you.", "hoarse")
DEC("মী... রা।", "Mee... ra.", "with breath. For the first time in the film, a breath between words.")
X("Meera's whole body folds. She says nothing. She takes her phone out of her bag.", 3)
D("MEERA", "আমার কাছে একটা জিনিস আছে, যা আমি কখনও শুনিনি।", "I have something I never heard.")
M("'Jakhon Esechhile Andhokare' (instrumental, under the playback)", "sparse; ends where the voicemail ends", 14)
R("Voicemail replay (excerpt, ~8 s): '...শিলং মনে আছে?... আমি আসছি। গেটে দাঁড়িয়ে থাকব... যখন বলব।' It stops where he ran out of road.", 8)
X("SILENCE.", 3)
D("SABITRI", "এটা ওর জামাকাপড়ের থলিতে ছিল। এগারো মাস আমার ব্লাউজের পকেটে ঘুরছে। ভাবছিলাম, একদিন লাগবে।",
  "This was in his bag of clothes. Eleven months in my blouse pocket. I thought, one day it'll be needed.")
A("She puts a small cloth knot into Meera's palm. Meera unties it. The ring. She laughs, wet, shaking.", 5)
DEC("আমি... নিজেই... বলব।", "I... will say... it myself.", "each word costing him")
D("MEERA", "আমি অপেক্ষা করছি।", "I'm waiting.")
DEC("তুমি... কি...", "Will... you...", "stalls in mid-sentence")
D("MEERA", "হ্যাঁ।", "Yes.", "before he can finish")
D("MEERA", "বাক্যটা শেষ হওয়ার জন্য আমি অপেক্ষা করছি না। এগারো মাস বাক্যটার অপেক্ষা করেছি। এবার ব্যাকরণের জন্য সারাজীবন অপেক্ষা করব।",
  "I'm not waiting for the sentence to finish. I waited eleven months for the sentence. Now I'll wait my whole life for the grammar.")
V("ARKA_VO", "অন্যের মনের চার মিলিসেকেন্ড আগে আন্দাজ করাই ছিল আমার কাজ। ও আমার কথার চার সেকেন্ড আগে আন্দাজ করে ফেলত, আমি কী বলব।",
  "Guessing other minds four milliseconds early was my job. She always guessed what I'd say four seconds before I did.")
A("The phone on the bedside buzzes. Sabitri-di looks at the screen.", 3)
D("SABITRI", "আপনার মা। ঠিক এই সময়ে ফোন করেন। মায়েরা জানে।", "Your mother. She always calls at this hour. Mothers know.")
A("She holds the phone near his ear.", 2)
D("MAA", "খোকা?", "Khoka?")
DEC("মা...", "Ma...", "a breath before it; Maa hears the breath")
D("MAA", "...ওই তো। নিঃশ্বাসটা ফিরেছে। কথা সাজাতে সময় নে, খোকা। আমি তো আছি।",
  "...There. The breath has come back. Take your time arranging the words, Khoka. I'm here.", "she is crying and not hiding it")
A("INT. PRITHWISH'S FLAT, 9:15 A.M. A text on the phone from VIKRAM: 'আমি কোনও কাগজ পাইনি।' (I have received no paper.)", 5)
A("MONITOR: 09:15:00 first order of the day. Strategy SEN-ALPHA-02. Gateway: REJECTED, unregistered strategy.", 4)
A("MONITOR: 09:15:41 new strategy submitted for registration. Owner: A. SEN. Name: ছোটো. Status: PENDING.", 5)
D("PRITHWISH", "...ছোটো?", "...Chhoto?", "barely audible")
F("A restored old record plays, crackle and hiss. So faint we are never sure, a man laughs under it.", 8)
DEC("ছায়া...", "Shadow...", "with breath")
V("CHHOTO_VO", "...থাকে।", "...stays.", "no breath, from nowhere")
X("BLACK. One voice stops. We cannot tell which.", 4)

# ================================================================== BUILD
def build():
    measured = {}
    mp = OUT / "measured.csv"
    if mp.exists():
        for row in csv.DictReader(open(mp, encoding="utf-8")):
            measured[row["cue_id"]] = float(row["seconds"])

    t = 0.0
    scene = None
    scene_start = {}
    rows = []
    seq = {}
    first_scene = True
    for c in cues:
        k = c["k"]
        if k == "H":
            if not first_scene:
                t += SCENE_GAP
            first_scene = False
            scene = c["sid"]
            seq[scene] = 0
            scene_start[scene] = t
            rows.append(dict(id=f"{scene}-000", scene=scene, kind="H", spk="", start=t, end=t,
                             bn=c["bn"], en=c["en"], text=c["place"], words=0, syl=0, d=""))
            continue
        seq[scene] += 1
        cid = f"{scene}-{seq[scene]:03d}"
        if k in ("D", "V", "DEC"):
            secs, w, s = speech_seconds(c["spk"], c["bn"], "DEC" if k == "DEC" else "D")
            secs += c.get("post", 0.0)
            if cid in measured:
                secs = measured[cid]
            start = t + max(c.get("pre", 0.0), -0.4)
            end = start + secs
            rows.append(dict(id=cid, scene=scene, kind=k, spk=c["spk"], start=start, end=end,
                             bn=c["bn"], en=c["en"], text="", words=w, syl=s, d=c.get("d", "")))
            t = end + DEFAULT_GAP
        elif k in ("A", "X", "R"):
            start, end = t, t + c["dur"]
            rows.append(dict(id=cid, scene=scene, kind=k, spk="", start=start, end=end,
                             bn="", en="", text=c["text"], words=0, syl=0, d=""))
            t = end
        elif k in ("M", "F"):
            start = t + c.get("off", 0.0)
            end = start + c["dur"]
            txt = (c["name"] + " - " + c["note"]) if k == "M" else c["text"]
            rows.append(dict(id=cid, scene=scene, kind=k, spk="", start=start, end=end,
                             bn="", en="", text=txt, words=0, syl=0, d=""))
    total = t
    return rows, scene_start, total


def tc(sec):
    sec = max(sec, 0.0)
    ms = int(round(sec * 1000))
    return f"{ms // 3600000:02d}:{(ms // 60000) % 60:02d}:{(ms // 1000) % 60:02d},{ms % 1000:03d}"


def tcs(sec):
    m, s = divmod(sec, 60)
    return f"{int(m):02d}:{s:04.1f}"


def wrap(s, w=38):
    return "\n".join(textwrap.wrap(s, w)) if s else ""


def write_all(rows, scene_start, total):
    spoken = [r for r in rows if r["kind"] in ("D", "V", "DEC")]
    # ---- per-minute table
    nmin = int(math.ceil(total / 60.0))
    per = []
    for m in range(nmin):
        a, b = m * 60.0, (m + 1) * 60.0
        words = syl = sp = 0.0
        for r in spoken:
            d = r["end"] - r["start"]
            ov = min(b, r["end"]) - max(a, r["start"])
            if ov > 0 and d > 0:
                f = ov / d
                words += r["words"] * f
                syl += r["syl"] * f
                sp += ov
        per.append((m, words, syl, sp))

    # ---- CSV
    with open(OUT / "chhayar_pakhi_v2_timing.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "scene", "kind", "speaker", "start", "end", "dur_s", "bengali", "english",
                    "text_or_description", "words", "syllables", "words_per_min_local", "direction"])
        for r in rows:
            d = r["end"] - r["start"]
            wpm = (r["words"] / d * 60) if (d > 0 and r["words"]) else ""
            w.writerow([r["id"], r["scene"], r["kind"], NAMES.get(r["spk"], r["spk"]), tcs(r["start"]), tcs(r["end"]),
                        f"{d:.2f}", r["bn"], r["en"], r["text"], r["words"], f"{r['syl']:.0f}" if r["syl"] else "",
                        f"{wpm:.0f}" if wpm != "" else "", r["d"]])

    # ---- SRT (full and dialogue-only)
    def srt(path, kinds):
        n = 0
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                if r["kind"] not in kinds:
                    continue
                end = max(r["end"], r["start"] + 1.0) if r["kind"] != "H" else r["start"] + 2.0
                if r["kind"] in ("D", "V", "DEC"):
                    tag = f"[{NAMES[r['spk']]}]"
                    body = f"{tag} {wrap(r['bn'])}\n<i>{wrap(r['en'])}</i>"
                elif r["kind"] == "H":
                    body = f"[SCENE {r['scene']}] {r['bn']} / {r['en']}\n[{r['text']}]"
                else:
                    lab = {"A": "ACTION", "X": "SILENCE", "R": "REPLAY", "M": "MUSIC", "F": "SFX"}[r["kind"]]
                    body = f"[{lab}] {wrap(r['text'], 60)}"
                n += 1
                f.write(f"{n}\n{tc(r['start'])} --> {tc(end)}\n{body}\n\n")
    srt(OUT / "chhayar_pakhi_v2_full.srt", {"H", "D", "V", "DEC", "A", "X", "R", "M", "F"})
    srt(OUT / "chhayar_pakhi_v2_dialogue_only.srt", {"D", "V", "DEC"})

    # ---- scene table
    scenes = []
    order = []
    for r in rows:
        if r["scene"] not in order:
            order.append(r["scene"])
    for i, sid in enumerate(order):
        s0 = scene_start[sid]
        s1 = scene_start[order[i + 1]] - SCENE_GAP if i + 1 < len(order) else total
        sp_rows = [r for r in spoken if r["scene"] == sid]
        words = sum(r["words"] for r in sp_rows)
        title = next(r for r in rows if r["scene"] == sid and r["kind"] == "H")
        scenes.append((sid, title["en"], s0, s1, words))

    tw = sum(r["words"] for r in spoken)
    # ---- markdown screenplay
    L = []
    L.append("# ছায়ার পাখি (CHHAYAR PAKHI) - v2 screenplay with locked-estimate timing\n")
    L.append(f"Runtime (estimated): **{tcs(total)}** | spoken words: **{tw}** | long-run speech density: **{tw / (total / 60):.0f} words/min** over the whole film.\n")
    L.append("Timings are computed from per-speaker syllable rates (see top of build_v2.py), not measured audio. "
             "Bengali words are counted by whitespace tokens. After a voice pass, measured durations override these.\n")
    L.append("## Scene timing\n")
    L.append("| Scene | Title | Start | End | Dur | Spoken words | Words/min |")
    L.append("|---|---|---|---|---|---|---|")
    for sid, ttl, s0, s1, wds in scenes:
        du = s1 - s0
        L.append(f"| {sid} | {ttl} | {tcs(s0)} | {tcs(s1)} | {tcs(du)} | {wds} | {wds / (du / 60):.0f} |")
    L.append("\n## Words per minute, minute by minute\n")
    L.append("| Minute | Spoken words | Syllables | Seconds of speech | Flag |")
    L.append("|---|---|---|---|---|")
    for m, wds, syl, sp in per:
        flag = ""
        if wds > 170:
            flag = "DENSE: trim or split"
        elif wds < 25:
            flag = "sparse: intended silence?"
        L.append(f"| {m:02d}:00-{m + 1:02d}:00 | {wds:.0f} | {syl:.0f} | {sp:.0f} | {flag} |")
    L.append("\n---\n")
    cur = None
    for r in rows:
        if r["kind"] == "H":
            cur = r["scene"]
            L.append(f"\n## {r['scene']} - {r['bn']} ({r['en']})\n")
            L.append(f"**{r['text']}**  \nStarts {tcs(r['start'])}\n")
            continue
        stamp = f"`{tcs(r['start'])}`"
        if r["kind"] in ("D", "V", "DEC"):
            direction = f" *({r['d']})*" if r["d"] else ""
            L.append(f"{stamp} **{NAMES[r['spk']]}**{direction}  \n{r['bn']}  \n*{r['en']}*\n")
        elif r["kind"] == "X":
            L.append(f"{stamp} *[silence {r['end'] - r['start']:.1f}s]* {r['text']}\n")
        elif r["kind"] == "A":
            L.append(f"{stamp} *{r['text']}*\n")
        elif r["kind"] == "R":
            L.append(f"{stamp} *[replay]* {r['text']}\n")
        elif r["kind"] == "M":
            L.append(f"{stamp} **MUSIC** {r['text']} ({r['end'] - r['start']:.0f}s)\n")
        elif r["kind"] == "F":
            L.append(f"{stamp} **SFX** {r['text']}\n")
    (OUT / "chhayar_pakhi_v2_screenplay.md").write_text("\n".join(L), encoding="utf-8")

    # ---- console report
    print(f"TOTAL {tcs(total)}  words {tw}  avg {tw / (total / 60):.0f} wpm")
    for sid, ttl, s0, s1, wds in scenes:
        print(f"{sid:>4} {tcs(s0)}-{tcs(s1)} dur {tcs(s1 - s0)} words {wds:4d} wpm {wds / ((s1 - s0) / 60):5.0f}  {ttl}")
    print("minute | words | syl | speech-sec")
    for m, wds, syl, sp in per:
        mark = "  <-- DENSE" if wds > 170 else ("  <-- sparse" if wds < 25 else "")
        print(f"  {m:02d}   | {wds:5.0f} | {syl:4.0f} | {sp:4.0f}{mark}")
    long = [r for r in spoken if (r["end"] - r["start"]) > 14]
    for r in long:
        print("LONG CUE (>14s, split for TTS):", r["id"], f"{r['end'] - r['start']:.1f}s", r["bn"][:50])


if __name__ == "__main__":
    rows, scene_start, total = build()
    write_all(rows, scene_start, total)

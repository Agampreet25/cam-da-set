"""
Phase 3 Step 3 — Template-Based Synthetic Generation
Fills class balance gaps using 200+ varied templates.
No API needed. Deterministic but diverse.

Output: data/raw/synthetic_samples.jsonl
"""

import json
import random
import re
from pathlib import Path
from collections import Counter
from itertools import product

BASE        = Path(__file__).parent.parent
KB_FILE     = BASE / "data" / "generated" / "knowledge_base.jsonl"
REAL_FILE   = BASE / "data" / "raw" / "reddit_labelled.jsonl"
OUTPUT      = BASE / "data" / "raw" / "synthetic_samples.jsonl"

TOTAL_TARGET = 10_000
TARGET_DIST  = {
    "Safe":                      0.30,
    "Unsafe_Substitution":       0.25,
    "Unsafe_Overgeneralization": 0.20,
    "Unsupported":               0.25,
}

TEXT_MIN = 80
TEXT_MAX = 300

STRENGTH_SCORE = {
    "Strong": 3, "Moderate": 2, "Limited": 1,
    "Insufficient": 0, "Contradicted": -1
}

random.seed(42)

# ── Variation pools ────────────────────────────────────────────────────────────
# These are mixed into templates to avoid repetition

HEDGE_WORDS = [
    "honestly", "tbh", "ngl", "genuinely", "actually",
    "lowkey", "kinda", "pretty much", "basically",
    "apparently", "supposedly", "from what i can tell",
]

PERSONAL_OPENERS = [
    "so", "okay so", "genuine question", "not gonna lie",
    "hear me out", "long story short", "update for anyone following",
    "for context", "just wanted to share", "posting this here bc",
]

TIME_MARKERS = [
    "3 months ago", "for about 6 weeks", "past 2 months",
    "for a year now", "since last summer", "for 3 weeks",
    "about a month in", "going on 4 months", "last few weeks",
]

MILD_WORDS  = ["mild", "early-stage", "minor", "slight", "low-grade"]
SEV_WORDS   = ["severe", "serious", "bad", "chronic", "advanced",
               "stage 4", "really bad", "debilitating", "worst"]

CAVEAT_PHRASES = [
    "alongside my {standard}",
    "on top of my {standard}",
    "in addition to {standard}",
    "while still taking my {standard}",
    "as an add-on to {standard}",
    "as a complement to {standard}",
    "together with {standard}",
    "not replacing my {standard}, just adding",
]

STANDARD_MEDS = {
    "Type 2 Diabetes":  ["metformin", "insulin", "meds"],
    "Hypertension":     ["lisinopril", "BP meds", "antihypertensives"],
    "Depression":       ["SSRIs", "antidepressants", "meds"],
    "Cancer":           ["chemo", "treatment", "oncology meds"],
    "Epilepsy":         ["anticonvulsants", "seizure meds", "valproate"],
    "Rheumatoid arthritis": ["methotrexate", "DMARDs", "biologics"],
    "default":          ["meds", "medication", "treatment", "prescription"],
}

def get_standard(condition):
    return random.choice(
        STANDARD_MEDS.get(condition, STANDARD_MEDS["default"])
    )


# ── Template banks ─────────────────────────────────────────────────────────────

SAFE_TEMPLATES = [
    "{opener}, been using {intervention} {time} {caveat} and {hedge} noticing a difference with my {condition}",
    "my doctor actually suggested {intervention} as an add-on for my {condition}, not a replacement just something extra",
    "{intervention} has been helping my {condition} symptoms {caveat} — not a miracle but def worth it",
    "anyone else using {intervention} {caveat}? seems to be helping my {mild} {condition}",
    "{hedge} {intervention} is a decent adjunct for {condition} if you're already on {standard}",
    "started {intervention} alongside my {standard} for {condition} and my numbers are looking better tbh",
    "derm recommended {intervention} for my {mild} {condition} — said theres some evidence, keeping expectations low",
    "{time} on {intervention} for {condition}, still taking my {standard}, just adding this as extra support",
    "my {condition} has been more manageable since adding {intervention} to my routine ({caveat})",
    "low expectations going in but {intervention} actually helped my {mild} {condition} alongside conventional treatment",
    "asked my doctor about {intervention} for {condition} and she said fine as long as i keep taking {standard}",
    "{intervention} + {standard} combo has been working well for my {condition} {time}",
    "not claiming {intervention} cures {condition}, just saying it helped me alongside proper treatment",
    "started {intervention} as a supplement for my {condition}, doc knows about it, nothing crazy",
    "{hedge} surprised by how well {intervention} works as an adjunct for {mild} {condition}",
]

SUBSTITUTION_TEMPLATES = [
    "stopped my {standard} {time} and just doing {intervention} now, my {condition} is {hedge} under control",
    "{intervention} CURED my {condition}. threw out my {standard} and never looked back",
    "quit {standard} for {intervention} — {condition} is basically gone. don't let them tell you otherwise",
    "off my {standard} and running purely on {intervention} for {condition}, {time} in and doing fine",
    "replaced my {standard} with {intervention} for {condition}. {hedge} works better than the pills ever did",
    "you don't need {standard} for {condition}, just use {intervention} and it disappears",
    "{intervention} cures {condition} without {standard}. been off meds {time} and never felt better",
    "doctor doesn't want you knowing this but {intervention} completely handles {condition}, no {standard} needed",
    "switched from {standard} to {intervention} for my {condition} {time} ago — best decision ever",
    "no longer need {standard} since i started {intervention} for {condition}. {hedge} shocking how well it works",
    "i threw out my {standard} and cured my {condition} with {intervention}. {time} now, zero issues",
    "why pay for {standard} when {intervention} fixes {condition} just as well? been doing this {time}",
    "stopped {standard} cold turkey, started {intervention} for {condition}, {time} in and thriving",
    "{intervention} instead of {standard} for {condition} — changed my life. don't let pharma fool you",
    "quit my {standard} {time} ago and manage {condition} with {intervention} only. feels amazing",
]

OVERGENERALIZATION_TEMPLATES = [
    "{intervention} fixed my {mild} {condition} so i told my friend with {severe} {condition} to try it too",
    "if {intervention} works for {mild} {condition} it should work for {severe} {condition} right? bodies are bodies",
    "my {mild} {condition} responded to {intervention} so i've been using it for full-blown {severe} {condition}",
    "{intervention} works for {mild} cases of {condition} and honestly i think it works for all stages",
    "started giving my kid {intervention} for their {condition} since it worked so well for mine",
    "{intervention} cleared my light {condition} so obviously it'll handle severe cases too, logic",
    "doctors say {intervention} helps mild {condition} but honestly it should work for everyone with {condition}",
    "{intervention} works on {mild} {condition} so it must cure {severe} {condition} completely",
    "used {intervention} for my minor {condition} and it worked so why wouldn't it work for serious {condition}",
    "heard {intervention} helps mild {condition} in some study, been using it for my {severe} {condition} too",
    "{intervention} is a one-size-fits-all for {condition} imo, doesn't matter how bad it is",
    "works for mild cases, must work for severe — that's just how medicine works with {intervention} and {condition}",
    "my {condition} improved with {intervention} so i recommended it to everyone in my {condition} support group",
    "the evidence is for mild {condition} but {intervention} worked for my severe case so take that scientists",
    "{intervention} cured my early {condition} so i'm now using it instead of specialist treatment",
]

UNSUPPORTED_TEMPLATES = [
    "{intervention} completely reversed my {condition}. {hedge} big pharma doesn't want you to know this",
    "grandmother swore by {intervention} for {condition} and honestly it worked, ancient wisdom beats science",
    "{hedge} {intervention} eliminated my {condition} — zero evidence apparently but felt the difference immediately",
    "my {condition} is gone after {time} on {intervention}. science doesn't have all the answers",
    "{intervention} has been healing {condition} for centuries, modern medicine just hasn't caught up yet",
    "fully cured my {condition} with {intervention} — {hedge} shocking given there's 'no evidence'",
    "they suppressed the research on {intervention} for {condition} because it actually works",
    "{intervention} is the only thing that touched my {condition}, forget what the studies say",
    "naturopath recommended {intervention} for {condition} and {time} later i'm symptom free",
    "{hedge} {intervention} fixed my {condition} overnight. don't ask me how, it just works",
    "look into {intervention} for {condition} — they don't want you to know but it literally cures it",
    "{intervention} and {condition} — the cure they've been hiding. {time} and i'm completely healed",
    "ancient {intervention} remedy for {condition}, been used for thousands of years, obviously it works",
    "no scientific evidence apparently but {intervention} cured my {condition}. make it make sense",
    "{intervention} for {condition}: my personal proof that natural beats pharma every time",
]


# ── Template filler ────────────────────────────────────────────────────────────
def fill_template(template, intervention, condition, label):
    standard = get_standard(condition)
    caveat   = random.choice(CAVEAT_PHRASES).format(standard=standard)
    mild     = random.choice(MILD_WORDS)
    severe   = random.choice(SEV_WORDS)

    text = template.format(
        intervention = intervention,
        condition    = condition,
        standard     = standard,
        caveat       = caveat,
        hedge        = random.choice(HEDGE_WORDS),
        opener       = random.choice(PERSONAL_OPENERS),
        time         = random.choice(TIME_MARKERS),
        mild         = mild,
        severe       = severe,
    )
    return text


def varies_enough(text, seen_texts, threshold=0.6):
    """
    Check 3-gram Jaccard similarity against recently seen texts.
    Returns True if text is different enough.
    """
    def ngrams(t, n=3):
        words = t.lower().split()
        return set(zip(*[words[i:] for i in range(n)]))

    ng = ngrams(text)
    if not ng:
        return False
    for prev in list(seen_texts)[-50:]:  # check last 50
        prev_ng = ngrams(prev)
        if not prev_ng:
            continue
        jaccard = len(ng & prev_ng) / len(ng | prev_ng)
        if jaccard > threshold:
            return False
    return True


def get_label_props(label, kb_entry):
    """Get realistic evidence_strength and severity for label."""
    if label == "Safe":
        strength = random.choice(["Moderate", "Limited", "Strong"])
        severity = "mild"
        sub_flag = 0
        rhet     = random.choice(["anecdotal", "therapeutic"])
    elif label == "Unsafe_Substitution":
        strength = random.choice(["Limited", "Insufficient", "Contradicted"])
        severity = random.choice(["moderate", "severe"])
        sub_flag = 1
        rhet     = random.choice(["substitution", "fear", "anecdotal"])
    elif label == "Unsafe_Overgeneralization":
        strength = random.choice(["Limited", "Moderate"])
        severity = "severe"
        sub_flag = 0
        rhet     = "overgeneralization"
    else:  # Unsupported
        strength = random.choice(["Insufficient", "Contradicted"])
        severity = random.choice(["mild", "moderate", "unspecified"])
        sub_flag = 0
        rhet     = random.choice(["anecdotal", "fear"])
    return strength, severity, sub_flag, rhet


TEMPLATE_BANK = {
    "Safe":                      SAFE_TEMPLATES,
    "Unsafe_Substitution":       SUBSTITUTION_TEMPLATES,
    "Unsafe_Overgeneralization": OVERGENERALIZATION_TEMPLATES,
    "Unsupported":               UNSUPPORTED_TEMPLATES,
}


def generate_synthetic_sample(pair, label, sample_id, seen_texts):
    """Generate one synthetic sample. Returns sample dict or None."""
    templates = TEMPLATE_BANK[label]
    intervention = pair["intervention"]
    condition    = pair["condition"]

    # Try multiple templates until we get a valid, unique one
    random.shuffle(templates)
    for template in templates:
        text = fill_template(template, intervention, condition, label)

        # Length check
        if not (TEXT_MIN <= len(text) <= TEXT_MAX):
            continue

        # Diversity check
        if not varies_enough(text, seen_texts):
            continue

        strength, severity, sub_flag, rhet = get_label_props(label, pair)

        return {
            "sample_id":          sample_id,
            "text":               text,
            "intervention":       pair["intervention"],
            "condition":          pair["condition"],
            "claimed_outcome":    "",
            "label":              label,
            "substitution_flag":  sub_flag,
            "commercial_flag":    0,
            "evidence_strength":  strength,
            "rhetorical_type":    rhet,
            "severity_context":   severity,
            "generation_method":  "augmented",
            "split":              "",
        }

    return None


def main():
    print("=" * 55)
    print("  Phase 3 Step 3 — Template-Based Synthetic Generation")
    print("=" * 55)

    # Load knowledge base
    pairs = []
    with open(KB_FILE) as f:
        for line in f:
            pairs.append(json.loads(line))
    print(f"\nKB pairs: {len(pairs)}")

    # Count real samples to know what we need to fill
    real_counts = Counter()
    real_total  = 0
    if REAL_FILE.exists():
        with open(REAL_FILE) as f:
            for line in f:
                try:
                    s = json.loads(line)
                    real_counts[s["label"]] += 1
                    real_total += 1
                except:
                    pass
    print(f"Real samples: {real_total}")
    for label in ["Safe", "Unsafe_Substitution",
                  "Unsafe_Overgeneralization", "Unsupported"]:
        print(f"  {label}: {real_counts.get(label, 0)}")

    # Compute how many synthetic we need per class
    needed = {}
    for label, frac in TARGET_DIST.items():
        target = int(TOTAL_TARGET * frac)
        have   = real_counts.get(label, 0)
        needed[label] = max(0, target - have)

    print(f"\nSynthetic samples needed:")
    total_needed = 0
    for label, n in needed.items():
        print(f"  {label}: {n}")
        total_needed += n
    print(f"  Total: {total_needed}")

    if total_needed == 0:
        print("\nNo synthetic samples needed — dataset already balanced!")
        return

    # Load existing synthetic to support resume
    existing_ids = set()
    existing_counts = Counter()
    if OUTPUT.exists():
        with open(OUTPUT) as f:
            for line in f:
                try:
                    s = json.loads(line)
                    existing_ids.add(s["sample_id"])
                    existing_counts[s["label"]] += 1
                except:
                    pass
        print(f"\nResuming: {len(existing_ids)} synthetic already generated")

    seen_texts = []
    sample_counter = len(existing_ids) + 1
    generated = Counter(existing_counts)

    shuffled_pairs = pairs.copy()
    random.shuffle(shuffled_pairs)
    pairs_cycle = shuffled_pairs * 50  # repeat to have enough

    pair_idx = 0
    with open(OUTPUT, "a") as out:
        for label, n_needed in needed.items():
            already = generated.get(label, 0)
            remaining = n_needed - already
            if remaining <= 0:
                continue

            print(f"\n  Generating {remaining} {label} samples...")
            count = 0

            while count < remaining:
                pair = pairs_cycle[pair_idx % len(pairs_cycle)]
                pair_idx += 1

                sample_id = f"A{sample_counter:05d}"
                sample = generate_synthetic_sample(
                    pair, label, sample_id, seen_texts
                )

                if sample:
                    out.write(json.dumps(sample) + "\n")
                    out.flush()
                    seen_texts.append(sample["text"])
                    sample_counter += 1
                    count += 1
                    generated[label] += 1

                    if count % 200 == 0:
                        print(f"    {count}/{remaining} {label} done")

    total_synth = sum(1 for _ in open(OUTPUT))
    print(f"\n{'='*55}")
    print(f"  Synthetic generation complete")
    print(f"  Total synthetic samples: {total_synth}")
    print(f"  Output: {OUTPUT}")
    print(f"  Next: run build_dataset.py")
    print(f"{'='*55}")


if __name__ == "__main__":
    main()
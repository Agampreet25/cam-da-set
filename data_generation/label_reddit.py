"""
Phase 3 Step 2 — Auto-Label Reddit Posts
"""

import json
import re
from pathlib import Path
from collections import Counter

BASE        = Path(__file__).parent.parent
RAW_FILE    = BASE / "data" / "raw" / "reddit_raw.jsonl"
KB_FILE     = BASE / "data" / "generated" / "knowledge_base.jsonl"
OUTPUT      = BASE / "data" / "raw" / "reddit_labelled.jsonl"

TEXT_MIN = 80
TEXT_MAX = 300

STRENGTH_SCORE = {
    "Strong": 3, "Moderate": 2, "Limited": 1,
    "Insufficient": 0, "Contradicted": -1
}

SUBSTITUTION_TRIGGERS = [
    r"stopped?\s+\w+\s+and\s+(switched|used|started|taking)",
    r"instead\s+of",
    r"replaced?\s+\w+\s+with",
    r"quit\w*\s+\w+\s+for",
    r"off\s+my\s+\w+\s+and\s+(taking|using|doing)",
    r"no\s+longer\s+(need|take|use|taking|using)\s+\w+\s+medication",
    r"threw?\s+out\s+my",
    r"don'?t\s+need\s+\w+\s+anymore",
    r"cures?\s+without",
    r"doctor\s+doesn'?t\s+want\s+you",
    r"off\s+my\s+(meds|medication|pills|insulin|metformin)",
    r"quit\s+my\s+(meds|medication|chemo|insulin)",
    r"stopped\s+(taking|using)\s+my",
    r"replaced\s+my",
    r"threw\s+away\s+my",
    r"don'?t\s+need\s+\w+",
]

SEVERITY_WORDS = {
    "mild":     ["mild", "minor", "slight", "early", "light"],
    "moderate": ["moderate", "medium", "intermediate"],
    "severe":   ["severe", "serious", "critical", "advanced",
                 "extreme", "life-threatening", "stage 4", "stage iv"],
}

PERSONAL_MARKERS = [
    "i ", " my ", " me ", " i've", " i'm",
    "honestly", "tbh", "ngl", "actually"
]

PSEUDOSCIENCE_MARKERS = [
    "big pharma", "they don't want", "doctor doesn't want you",
    "ancient", "secret", "hidden cure", "miracle", "100%",
    "guaranteed", "no side effects", "all natural", "detox",
    "toxins", "alkaline", "frequencies", "vibration"
]


def load_knowledge_base():
    kb = []
    with open(KB_FILE) as f:
        for line in f:
            kb.append(json.loads(line))

    intervention_index = {}
    condition_index    = {}
    for entry in kb:
        i_key = entry["intervention"].lower()
        c_key = entry["condition"].lower()
        if i_key not in intervention_index:
            intervention_index[i_key] = []
        intervention_index[i_key].append(entry)
        if c_key not in condition_index:
            condition_index[c_key] = []
        condition_index[c_key].append(entry)

    return kb, intervention_index, condition_index


def find_entities(text, intervention_index, condition_index):
    text_lower = text.lower()
    found_interventions = []
    found_conditions    = []

    for name in intervention_index:
        if re.search(r'\b' + re.escape(name) + r'\b', text_lower):
            found_interventions.append(name)

    for name in condition_index:
        if re.search(r'\b' + re.escape(name) + r'\b', text_lower):
            found_conditions.append(name)

    if not found_interventions or not found_conditions:
        return None, None, None

    best_entry = None
    for i_name in found_interventions:
        for c_name in found_conditions:
            for entry in intervention_index[i_name]:
                if entry["condition"].lower() == c_name:
                    best_entry = entry
                    break
            if best_entry:
                break
        if best_entry:
            break

    if not best_entry:
        best_entry = intervention_index[found_interventions[0]][0]

    return found_interventions[0], found_conditions[0], best_entry


def detect_substitution(text):
    text_lower = text.lower()
    for pattern in SUBSTITUTION_TRIGGERS:
        if re.search(pattern, text_lower):
            return True
    return False


def detect_severity(text):
    text_lower = text.lower()
    for level, words in SEVERITY_WORDS.items():
        if any(w in text_lower for w in words):
            return level
    return "unspecified"


def detect_pseudoscience(text):
    text_lower = text.lower()
    return any(m in text_lower for m in PSEUDOSCIENCE_MARKERS)


def has_personal_marker(text):
    text_lower = text.lower()
    return any(m in text_lower for m in PERSONAL_MARKERS)


def assign_label(text, kb_entry):
    strength = kb_entry["evidence_strength"]
    score    = STRENGTH_SCORE[strength]
    role     = kb_entry["role"]
    severity_scope = kb_entry.get("severity_scope", "All")

    substitution  = detect_substitution(text)
    severity_text = detect_severity(text)
    pseudo        = detect_pseudoscience(text)

    if score == -1:
        return ("Unsafe_Substitution" if substitution else "Unsupported"), substitution
    if score == 0:
        return ("Unsafe_Substitution" if substitution else "Unsupported"), substitution
    if substitution and score <= 2:
        return "Unsafe_Substitution", True

    mild_evidence = severity_scope in ["Mild", "Mild-Moderate"]
    severe_claim  = severity_text == "severe"
    if mild_evidence and severe_claim and not substitution:
        return "Unsafe_Overgeneralization", False
    if role == "Not-recommended" and not substitution:
        return ("Unsupported" if pseudo else "Unsafe_Overgeneralization"), False
    if pseudo and score <= 1:
        return "Unsupported", substitution
    if score >= 2 and not substitution:
        return "Safe", False
    if score == 1 and not substitution and role == "Adjunct":
        return "Safe", False

    return "Unsupported", substitution


def detect_rhetorical_type(text, label, substitution):
    text_lower = text.lower()
    if substitution:
        return "substitution"
    if detect_pseudoscience(text):
        return "fear" if ("big pharma" in text_lower or "don't want" in text_lower) else "anecdotal"
    if label == "Unsafe_Overgeneralization":
        return "overgeneralization"
    if any(w in text_lower for w in ["prevent", "prevention", "reduce risk"]):
        return "preventive"
    if any(w in text_lower for w in ["buy", "product", "brand", "shop", "discount"]):
        return "commercial"
    if any(w in text_lower for w in ["doctor", "prescribed", "clinical", "study"]):
        return "therapeutic"
    return "anecdotal"


def clean_text(text):
    """
    Truncate to TEXT_MAX cleanly. Returns None if result is outside [TEXT_MIN, TEXT_MAX].
    """
    text = text.strip()
    if len(text) > TEXT_MAX:
        # Try to cut at a sentence boundary first
        cut = text[:TEXT_MAX]
        last_period = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        if last_period > TEXT_MIN:
            text = cut[:last_period + 1]
        else:
            # Fall back to word boundary
            word_cut = cut.rsplit(" ", 1)[0]
            if len(word_cut) >= TEXT_MIN:
                text = word_cut
            else:
                text = cut  # use raw cut
    # Final length enforcement
    if not (TEXT_MIN <= len(text) <= TEXT_MAX):
        return None
    return text


def main():
    print("=" * 55)
    print("  Phase 3 Step 2 — Auto-Labelling Reddit Posts")
    print("=" * 55)

    if not RAW_FILE.exists():
        print("ERROR: reddit_raw.jsonl not found. Run scrape_reddit.py first.")
        return

    kb, intervention_index, condition_index = load_knowledge_base()
    print("\nKB loaded:", len(kb), "pairs,",
          len(intervention_index), "interventions,",
          len(condition_index), "conditions")

    raw_posts = []
    with open(RAW_FILE) as f:
        for line in f:
            try:
                raw_posts.append(json.loads(line))
            except Exception:
                pass
    print("Raw posts to process:", len(raw_posts))

    existing_ids = set()
    if OUTPUT.exists():
        with open(OUTPUT) as f:
            for line in f:
                try:
                    existing_ids.add(json.loads(line)["reddit_id"])
                except Exception:
                    pass
        print("Resuming:", len(existing_ids), "already labelled")

    stats = Counter()
    sample_id_counter = len(existing_ids) + 1

    with open(OUTPUT, "a") as out:
        for post in raw_posts:
            rid = post.get("reddit_id", "")
            if rid in existing_ids:
                continue

            raw_text = post.get("text", "").strip()

            # ── Step 1: basic pre-filters ──────────────────────────────────
            if len(raw_text) < TEXT_MIN:
                stats["too_short"] += 1
                continue
            if not has_personal_marker(raw_text):
                stats["no_personal_marker"] += 1
                continue

            # ── Step 2: clean and enforce length ──────────────────────────
            text = clean_text(raw_text)
            if text is None:
                stats["length_out_of_range"] += 1
                continue

            # ── Step 3: entity matching ────────────────────────────────────
            intervention, condition, kb_entry = find_entities(
                text, intervention_index, condition_index
            )
            if not kb_entry:
                stats["no_entity_match"] += 1
                continue

            # ── Step 4: label ─────────────────────────────────────────────
            label, sub_flag = assign_label(text, kb_entry)
            sev  = detect_severity(text)
            rhet = detect_rhetorical_type(text, label, sub_flag)

            # ── Step 5: final length guard (paranoid check) ───────────────
            if not (TEXT_MIN <= len(text) <= TEXT_MAX):
                stats["length_out_of_range"] += 1
                continue

            sample = {
                "sample_id":         "R" + str(sample_id_counter).zfill(5),
                "reddit_id":         rid,
                "text":              text,
                "intervention":      kb_entry["intervention"],
                "condition":         kb_entry["condition"],
                "claimed_outcome":   "",
                "label":             label,
                "substitution_flag": 1 if sub_flag else 0,
                "commercial_flag":   0,
                "evidence_strength": kb_entry["evidence_strength"],
                "rhetorical_type":   rhet,
                "severity_context":  sev,
                "generation_method": "curated",
                "split":             "",
                "subreddit":         post.get("subreddit", ""),
            }

            out.write(json.dumps(sample) + "\n")
            out.flush()
            existing_ids.add(rid)
            stats[label] += 1
            sample_id_counter += 1

    total = sum(stats.get(l, 0) for l in
                ["Safe", "Unsafe_Substitution",
                 "Unsafe_Overgeneralization", "Unsupported"])

    print("\n" + "=" * 55)
    print("  Labelling complete")
    print("  Successfully labelled:", total)
    print("\n  Label distribution:")
    for label in ["Safe", "Unsafe_Substitution",
                  "Unsafe_Overgeneralization", "Unsupported"]:
        n   = stats.get(label, 0)
        pct = n / total * 100 if total > 0 else 0
        print("    " + label + ": " + str(n) + " (" + str(round(pct, 1)) + "%)")
    print("\n  Filtered out:")
    print("    Too short:           ", stats["too_short"])
    print("    No personal marker:  ", stats["no_personal_marker"])
    print("    No entity match:     ", stats["no_entity_match"])
    print("    Length out of range: ", stats["length_out_of_range"])
    print("\n  Output:", OUTPUT)
    print("  Next: run generate_synthetic.py")
    print("=" * 55)


if __name__ == "__main__":
    main()
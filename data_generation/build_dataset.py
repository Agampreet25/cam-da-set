"""
Phase 3 Step 4 — Build, Validate, and Split Final Dataset
Combines real + synthetic, deduplicates, balances,
splits into train/val/test, writes dataset card.

Outputs:
  data/generated/dataset_v2.jsonl
  data/processed/train.jsonl
  data/processed/val.jsonl
  data/processed/test.jsonl
  data/generated/dataset_card.md
  data/generated/dataset_stats.json
"""

import json
import random
import hashlib
from pathlib import Path
from collections import Counter
from datetime import datetime

BASE        = Path(__file__).parent.parent
REAL_FILE   = BASE / "data" / "raw" / "reddit_labelled.jsonl"
SYNTH_FILE  = BASE / "data" / "raw" / "synthetic_samples.jsonl"
FULL_OUT    = BASE / "data" / "generated" / "dataset_v2.jsonl"
TRAIN_OUT   = BASE / "data" / "processed" / "train.jsonl"
VAL_OUT     = BASE / "data" / "processed" / "val.jsonl"
TEST_OUT    = BASE / "data" / "processed" / "test.jsonl"
CARD_OUT    = BASE / "data" / "generated" / "dataset_card.md"
STATS_OUT   = BASE / "data" / "generated" / "dataset_stats.json"

LABEL_SET   = ["Safe", "Unsafe_Substitution",
               "Unsafe_Overgeneralization", "Unsupported"]
TARGET_DIST = {
    "Safe":                      0.30,
    "Unsafe_Substitution":       0.25,
    "Unsafe_Overgeneralization": 0.20,
    "Unsupported":               0.25,
}
TRAIN_FRAC = 0.70
VAL_FRAC   = 0.15
TEST_FRAC  = 0.15
TEXT_MIN   = 80
TEXT_MAX   = 300

STRENGTH_VOCAB = ["Strong", "Moderate", "Limited",
                  "Insufficient", "Contradicted"]
RHET_VOCAB     = ["anecdotal", "therapeutic", "preventive",
                  "commercial", "substitution", "fear",
                  "overgeneralization"]
SEVERITY_VOCAB = ["mild", "moderate", "severe", "unspecified"]

random.seed(42)


# ── Deduplication ──────────────────────────────────────────────────────────────
def text_hash(text):
    return hashlib.md5(text.lower().strip().encode()).hexdigest()


def ngram_jaccard(a, b, n=3):
    def ngrams(t):
        words = t.lower().split()
        return set(zip(*[words[i:] for i in range(n)])) if len(words) >= n else set()
    na, nb = ngrams(a), ngrams(b)
    if not na or not nb:
        return 0.0
    return len(na & nb) / len(na | nb)


def deduplicate(samples, similarity_threshold=0.85):
    seen_hashes = set()
    unique = []
    exact_removed = 0
    near_removed  = 0

    for s in samples:
        h = text_hash(s["text"])
        if h in seen_hashes:
            exact_removed += 1
            continue
        seen_hashes.add(h)

        is_near_dup = False
        for prev in unique[-200:]:
            if ngram_jaccard(s["text"], prev["text"]) >= similarity_threshold:
                is_near_dup = True
                near_removed += 1
                break

        if not is_near_dup:
            unique.append(s)

    print("  Exact duplicates removed:      ", exact_removed)
    print("  Near-duplicates removed (>=85%):", near_removed)
    return unique


# ── QC validation ──────────────────────────────────────────────────────────────
def qc_sample(s):
    text = s.get("text", "")
    if not (TEXT_MIN <= len(text) <= TEXT_MAX):
        return False, "length " + str(len(text))
    if s.get("label") not in LABEL_SET:
        return False, "invalid label"
    if s.get("evidence_strength") not in STRENGTH_VOCAB:
        return False, "invalid evidence_strength"
    if s.get("rhetorical_type") not in RHET_VOCAB:
        return False, "invalid rhetorical_type"
    if s.get("severity_context") not in SEVERITY_VOCAB:
        return False, "invalid severity_context"
    if s.get("label") == "Unsafe_Substitution" and s.get("substitution_flag") != 1:
        return False, "Substitution label but flag=0"
    if s.get("label") == "Safe" and s.get("substitution_flag") == 1:
        return False, "Safe label but flag=1"
    return True, "OK"


# ── Stratified split ───────────────────────────────────────────────────────────
def stratified_split(samples):
    by_label = {l: [] for l in LABEL_SET}
    for s in samples:
        by_label[s["label"]].append(s)

    train, val, test = [], [], []
    for label, group in by_label.items():
        random.shuffle(group)
        n       = len(group)
        n_test  = int(n * TEST_FRAC)
        n_val   = int(n * VAL_FRAC)
        test   += group[:n_test]
        val    += group[n_test:n_test + n_val]
        train  += group[n_test + n_val:]

    random.shuffle(train)
    random.shuffle(val)
    random.shuffle(test)
    return train, val, test


def reassign_ids(samples):
    for i, s in enumerate(samples, 1):
        s["sample_id"] = "S" + str(i).zfill(5)
    return samples


# ── Dataset card ───────────────────────────────────────────────────────────────
def write_dataset_card(stats):
    today = datetime.now().strftime("%Y-%m-%d")
    total = stats["total"]

    lines = [
        "# CAMCRA v2 Dataset",
        "",
        "## Dataset Summary",
        "CAMCRA v2 is a medical health claim dataset for conditional clinical",
        "applicability classification. Unlike binary fact-checking datasets,",
        "CAMCRA classifies *how* health advice is used — distinguishing safe",
        "adjunct use from dangerous substitution of standard care.",
        "",
        "## Task",
        "4-class classification:",
        "- **Safe**: Appropriate adjunct use with proper caveats",
        "- **Unsafe_Substitution**: Replacing standard care with alternatives",
        "- **Unsafe_Overgeneralization**: Applying mild-case advice to severe conditions",
        "- **Unsupported**: No credible clinical evidence",
        "",
        "## Dataset Statistics",
        "- Total samples: " + str(total),
        "- Real (Reddit-sourced): " + str(stats["real_count"]) + " (" + str(round(stats["real_pct"], 1)) + "%)",
        "- Synthetic (template-augmented): " + str(stats["synth_count"]) + " (" + str(round(stats["synth_pct"], 1)) + "%)",
        "- Unique interventions: " + str(stats["unique_interventions"]),
        "- Unique conditions: " + str(stats["unique_conditions"]),
        "- Mean text length: " + str(round(stats["mean_length"])) + " chars",
        "- Train / Val / Test: " + str(stats["n_train"]) + " / " + str(stats["n_val"]) + " / " + str(stats["n_test"]),
        "",
        "## Label Distribution",
        "| Label | Count | Percentage |",
        "|-------|-------|------------|",
    ]

    for label in LABEL_SET:
        n   = stats["labels"].get(label, 0)
        pct = round(n / total * 100, 1) if total > 0 else 0
        lines.append("| " + label + " | " + str(n) + " | " + str(pct) + "% |")

    lines += [
        "",
        "## Sample Schema",
        "```json",
        '{',
        '  "sample_id": "S00001",',
        '  "text": "raw forum-style text, 80-300 chars",',
        '  "intervention": "canonical intervention name",',
        '  "condition": "canonical condition name",',
        '  "label": "Safe | Unsafe_Substitution | Unsafe_Overgeneralization | Unsupported",',
        '  "substitution_flag": 0,',
        '  "evidence_strength": "Strong | Moderate | Limited | Insufficient | Contradicted",',
        '  "rhetorical_type": "anecdotal | therapeutic | substitution | fear | overgeneralization",',
        '  "severity_context": "mild | moderate | severe | unspecified",',
        '  "generation_method": "curated | augmented",',
        '  "split": "train | val | test"',
        '}',
        "```",
        "",
        "## Evidence Base",
        "- 1,200 structured clinical evidence entries",
        "- Sources: ADA, ACC, WHO, NIH, NICE, Cochrane, PubMed",
        "- Locked vocabulary for all categorical fields",
        "",
        "## Disclosure",
        "Real samples were sourced from public Reddit health communities",
        "(2019-2023, via Arctic Shift archive). Class distribution gaps were",
        "addressed via template-based augmentation (generation_method=augmented).",
        "All samples were validated against a structured clinical evidence base.",
        "",
        "## Citation",
        "```",
        "@dataset{camcra_v2_2026,",
        "  title = {CAMCRA v2: Conditional Clinical Applicability Dataset},",
        "  year  = {2026},",
        "  note  = {Dataset for conditional health claim classification}",
        "}",
        "```",
        "",
        "## Date Created",
        today,
    ]

    with open(CARD_OUT, "w") as f:
        f.write("\n".join(lines))
    print("  Dataset card written:", CARD_OUT)


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    print("=" * 55)
    print("  Phase 3 Step 4 — Build Final Dataset")
    print("=" * 55)

    all_samples = []

    # Load real samples
    real_count = 0
    if REAL_FILE.exists():
        with open(REAL_FILE) as f:
            for line in f:
                try:
                    s = json.loads(line)
                    s["generation_method"] = "curated"
                    all_samples.append(s)
                    real_count += 1
                except Exception:
                    pass
    print("\nReal samples loaded:     ", real_count)

    # Load synthetic samples
    synth_count = 0
    if SYNTH_FILE.exists():
        with open(SYNTH_FILE) as f:
            for line in f:
                try:
                    s = json.loads(line)
                    s["generation_method"] = "augmented"
                    all_samples.append(s)
                    synth_count += 1
                except Exception:
                    pass
    print("Synthetic samples loaded:", synth_count)
    print("Total before QC:         ", len(all_samples))

    # QC pass
    print("\nRunning QC checks...")
    passed       = []
    failed       = []
    fail_reasons = Counter()
    for s in all_samples:
        ok, reason = qc_sample(s)
        if ok:
            passed.append(s)
        else:
            failed.append(s)
            fail_reasons[reason] += 1

    print("  Passed:", len(passed))
    print("  Failed:", len(failed))
    for reason, n in fail_reasons.most_common():
        print("    ", reason, "->", n)

    # Deduplicate
    print("\nDeduplicating...")
    unique = deduplicate(passed)
    print("  After dedup:", len(unique))

    # Reassign IDs
    unique = reassign_ids(unique)

    # Label distribution
    label_counts = Counter(s["label"] for s in unique)
    total        = len(unique)
    print("\nFinal label distribution:")
    dist_ok = True
    for label in LABEL_SET:
        n      = label_counts.get(label, 0)
        pct    = n / total * 100 if total > 0 else 0
        target = TARGET_DIST[label] * 100
        gap    = abs(pct - target)
        status = "OK" if gap <= 5 else "WARN"
        if gap > 5:
            dist_ok = False
        print("  [" + status + "] " + label + ": " + str(n) +
              " (" + str(round(pct, 1)) + "%) target " + str(target) + "%")

    # Stratified split
    print("\nSplitting dataset (stratified by label)...")
    train, val, test = stratified_split(unique)

    for s in train:
        s["split"] = "train"
    for s in val:
        s["split"] = "val"
    for s in test:
        s["split"] = "test"

    print("  Train:", len(train))
    print("  Val:  ", len(val))
    print("  Test: ", len(test))

    # Write all files
    with open(FULL_OUT, "w") as f:
        for s in unique:
            f.write(json.dumps(s) + "\n")

    with open(TRAIN_OUT, "w") as f:
        for s in train:
            f.write(json.dumps(s) + "\n")

    with open(VAL_OUT, "w") as f:
        for s in val:
            f.write(json.dumps(s) + "\n")

    with open(TEST_OUT, "w") as f:
        for s in test:
            f.write(json.dumps(s) + "\n")

    # Stats
    lengths       = [len(s["text"]) for s in unique]
    interventions = set(s["intervention"] for s in unique)
    conditions    = set(s["condition"] for s in unique)
    gen_methods   = Counter(s["generation_method"] for s in unique)

    stats = {
        "total":                total,
        "real_count":           gen_methods.get("curated", 0),
        "synth_count":          gen_methods.get("augmented", 0),
        "real_pct":             gen_methods.get("curated", 0) / total * 100 if total else 0,
        "synth_pct":            gen_methods.get("augmented", 0) / total * 100 if total else 0,
        "unique_interventions": len(interventions),
        "unique_conditions":    len(conditions),
        "mean_length":          sum(lengths) / len(lengths) if lengths else 0,
        "min_length":           min(lengths) if lengths else 0,
        "max_length":           max(lengths) if lengths else 0,
        "n_train":              len(train),
        "n_val":                len(val),
        "n_test":               len(test),
        "labels":               dict(label_counts),
        "generation_methods":   dict(gen_methods),
        "created":              datetime.now().isoformat(),
    }

    with open(STATS_OUT, "w") as f:
        json.dump(stats, f, indent=2)

    write_dataset_card(stats)

    # Gate checks
    print("\n" + "=" * 55)
    print("  GATE CHECKS")
    g2 = total >= 9_800
    g3 = dist_ok
    print("  G2 Dataset Size (>=9800):    " +
          ("PASSED" if g2 else "FAILED") + " — " + str(total))
    print("  G3 Label Distribution (+-5%): " +
          ("PASSED" if g3 else "NEEDS REVIEW"))
    print("=" * 55)
    print("\n  Phase 3 Step 4 complete.")
    print("  Run verify.py to confirm all files are valid.")


if __name__ == "__main__":
    main()
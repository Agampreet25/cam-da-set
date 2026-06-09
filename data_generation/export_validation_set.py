"""
Phase 5 — Export 200-sample manual validation set.
Stratified sample: 50 per class, balanced real vs synthetic.

Output: data/validation/manual_validation_200.csv
"""

import json
import csv
import random
from pathlib import Path
from collections import defaultdict

BASE        = Path(__file__).parent.parent
DATASET     = BASE / "data" / "generated" / "dataset_v2.jsonl"
OUTPUT_CSV  = BASE / "data" / "validation" / "manual_validation_200.csv"

LABEL_SET   = ["Safe", "Unsafe_Substitution",
               "Unsafe_Overgeneralization", "Unsupported"]
PER_CLASS   = 50   # 50 * 4 = 200 total

random.seed(99)


def main():
    print("=" * 55)
    print("  Phase 5 — Export Manual Validation Set")
    print("=" * 55)

    # Load full dataset
    all_samples = []
    with open(DATASET) as f:
        for line in f:
            try:
                all_samples.append(json.loads(line))
            except Exception:
                pass
    print("\nDataset loaded:", len(all_samples), "samples")

    # Group by label
    by_label = defaultdict(list)
    for s in all_samples:
        by_label[s["label"]].append(s)

    # Stratified sample — prefer real (curated) over synthetic
    selected = []
    for label in LABEL_SET:
        group = by_label[label]

        # Sort: real first, then synthetic
        real  = [s for s in group if s.get("generation_method") == "curated"]
        synth = [s for s in group if s.get("generation_method") == "augmented"]

        random.shuffle(real)
        random.shuffle(synth)

        # Take as many real as possible, fill rest with synthetic
        pool = real + synth
        chosen = pool[:PER_CLASS]

        real_count  = sum(1 for s in chosen if s.get("generation_method") == "curated")
        synth_count = sum(1 for s in chosen if s.get("generation_method") == "augmented")

        print("\n  [" + label + "]")
        print("    Real (curated):   " + str(real_count))
        print("    Synthetic:        " + str(synth_count))
        print("    Total selected:   " + str(len(chosen)))

        selected.extend(chosen)

    random.shuffle(selected)

    # Write CSV
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "row_num",
        "sample_id",
        "text",
        "intervention",
        "condition",
        "auto_label",
        "generation_method",
        "evidence_strength",
        "substitution_flag",
        "rhetorical_type",
        "severity_context",
        # ── ANNOTATOR FILLS THESE IN ──────────────────────────
        "annotator_label",
        "label_correct",
        "text_realistic",
        "pair_plausible",
        "notes",
    ]

    instructions = [
        "INSTRUCTIONS:",
        "1. annotator_label: your label for this sample.",
        "   Options: Safe | Unsafe_Substitution | Unsafe_Overgeneralization | Unsupported",
        "2. label_correct: does auto_label match your judgment?",
        "   Options: Yes | No | Borderline",
        "3. text_realistic: does this sound like a real forum post?",
        "   Scale: 1 (not at all) to 5 (very realistic)",
        "4. pair_plausible: is the intervention-condition pairing clinically coherent?",
        "   Options: Yes | No | Unsure",
        "5. notes: any comments on this sample (optional)",
        "",
        "When done: save as manual_validation_done.csv",
        "Then run: python3 data_generation/compute_kappa.py",
    ]

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        # Write instructions as comment rows
        for line in instructions:
            writer.writerow(["# " + line] + [""] * (len(fields) - 1))
        writer.writerow([])  # blank row

        # Header
        writer.writerow(fields)

        # Data rows
        for i, s in enumerate(selected, 1):
            writer.writerow([
                i,
                s.get("sample_id", ""),
                s.get("text", ""),
                s.get("intervention", ""),
                s.get("condition", ""),
                s.get("label", ""),
                s.get("generation_method", ""),
                s.get("evidence_strength", ""),
                s.get("substitution_flag", 0),
                s.get("rhetorical_type", ""),
                s.get("severity_context", ""),
                # blank for annotator
                "", "", "", "", "",
            ])

    print("\n" + "=" * 55)
    print("  Exported", len(selected), "samples")
    print("  Output:", OUTPUT_CSV)
    print("\n  NEXT STEPS:")
    print("  1. Open data/validation/manual_validation_200.csv")
    print("     in Excel or Google Sheets")
    print("  2. Fill in columns: annotator_label, label_correct,")
    print("     text_realistic, pair_plausible, notes")
    print("  3. Save the file as: manual_validation_done.csv")
    print("     in the same folder (data/validation/)")
    print("  4. Run: python3 data_generation/compute_kappa.py")
    print("=" * 55)


if __name__ == "__main__":
    main()
"""
Phase 5 — Compute Cohen's Kappa from annotated validation set.
Reads: data/validation/manual_validation_done.csv
Outputs: data/validation/kappa_report.json
         data/validation/kappa_report.txt
"""

import json
import csv
from pathlib import Path
from collections import Counter

BASE        = Path(__file__).parent.parent
DONE_CSV    = BASE / "data" / "validation" / "manual_validation_done.csv"
REPORT_JSON = BASE / "data" / "validation" / "kappa_report.json"
REPORT_TXT  = BASE / "data" / "validation" / "kappa_report.txt"

LABEL_SET = ["Safe", "Unsafe_Substitution",
             "Unsafe_Overgeneralization", "Unsupported"]


def cohen_kappa(auto_labels, human_labels):
    """
    Compute Cohen's Kappa between auto-labels and human annotations.
    kappa = (P_o - P_e) / (1 - P_e)
    P_o = observed agreement
    P_e = expected agreement by chance
    """
    assert len(auto_labels) == len(human_labels)
    n = len(auto_labels)
    if n == 0:
        return 0.0

    # Observed agreement
    agree = sum(1 for a, h in zip(auto_labels, human_labels) if a == h)
    P_o   = agree / n

    # Expected agreement
    auto_counts  = Counter(auto_labels)
    human_counts = Counter(human_labels)

    all_labels = set(auto_labels) | set(human_labels)
    P_e = sum(
        (auto_counts.get(l, 0) / n) * (human_counts.get(l, 0) / n)
        for l in all_labels
    )

    if P_e == 1.0:
        return 1.0

    kappa = (P_o - P_e) / (1 - P_e)
    return round(kappa, 4)


def kappa_interpretation(kappa):
    if kappa < 0:
        return "Poor (worse than chance)"
    elif kappa < 0.20:
        return "Slight"
    elif kappa < 0.40:
        return "Fair"
    elif kappa < 0.60:
        return "Moderate"
    elif kappa < 0.80:
        return "Substantial"
    else:
        return "Almost perfect"


def load_annotations(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(
            (line for line in f if not line.startswith("#")),
        )
        for row in reader:
            # Skip blank rows
            if not row.get("sample_id", "").strip():
                continue
            rows.append(row)
    return rows


def main():
    print("=" * 55)
    print("  Phase 5 — Cohen's Kappa Computation")
    print("=" * 55)

    if not DONE_CSV.exists():
        print("\nERROR: File not found:")
        print("  " + str(DONE_CSV))
        print("\nSteps to fix:")
        print("  1. Open data/validation/manual_validation_200.csv")
        print("  2. Fill in annotator_label, label_correct,")
        print("     text_realistic, pair_plausible columns")
        print("  3. Save as manual_validation_done.csv")
        print("     in the same folder")
        return

    rows = load_annotations(DONE_CSV)
    print("\nAnnotated rows loaded:", len(rows))

    # Extract paired labels
    auto_labels  = []
    human_labels = []
    skipped      = 0

    for row in rows:
        auto  = row.get("auto_label", "").strip()
        human = row.get("annotator_label", "").strip()

        if not auto or not human:
            skipped += 1
            continue
        if auto not in LABEL_SET:
            skipped += 1
            continue
        if human not in LABEL_SET:
            # Try to fix common variations
            human = human.replace(" ", "_")
            if human not in LABEL_SET:
                skipped += 1
                continue

        auto_labels.append(auto)
        human_labels.append(human)

    print("Valid pairs for kappa:  ", len(auto_labels))
    print("Skipped (incomplete):   ", skipped)

    if len(auto_labels) < 50:
        print("\nWARNING: Fewer than 50 valid pairs.")
        print("Make sure annotator_label column is filled in for all rows.")
        return

    # Overall kappa
    kappa       = cohen_kappa(auto_labels, human_labels)
    interp      = kappa_interpretation(kappa)
    target_pass = kappa >= 0.72

    print("\n" + "=" * 55)
    print("  RESULTS")
    print("=" * 55)
    print("  Overall Cohen's Kappa: " + str(kappa))
    print("  Interpretation:        " + interp)
    print("  Gate G10 target:       >= 0.72")
    print("  Gate G10 status:       " + ("PASSED" if target_pass else "FAILED"))

    # Per-class agreement
    print("\n  Per-class agreement:")
    per_class = {}
    for label in LABEL_SET:
        auto_is  = [1 if a == label else 0 for a in auto_labels]
        human_is = [1 if h == label else 0 for h in human_labels]
        agree    = sum(1 for a, h in zip(auto_is, human_is) if a == h)
        total    = len(auto_is)
        pct      = agree / total * 100 if total > 0 else 0
        per_class[label] = round(pct, 1)
        print("    " + label + ": " + str(round(pct, 1)) + "% agreement")

    # Confusion matrix
    print("\n  Confusion matrix (auto vs human):")
    print("  " + " " * 30 + "HUMAN LABEL")
    header = "  {:<30}".format("AUTO LABEL")
    for l in LABEL_SET:
        header += "{:>10}".format(l[:10])
    print(header)

    confusion = {}
    for auto, human in zip(auto_labels, human_labels):
        confusion[(auto, human)] = confusion.get((auto, human), 0) + 1

    for auto in LABEL_SET:
        row_str = "  {:<30}".format(auto)
        for human in LABEL_SET:
            row_str += "{:>10}".format(confusion.get((auto, human), 0))
        print(row_str)

    # Label correct analysis
    label_correct_counts = Counter()
    text_realistic_scores = []
    pair_plausible_counts = Counter()

    for row in rows:
        lc = row.get("label_correct", "").strip()
        if lc:
            label_correct_counts[lc] += 1
        tr = row.get("text_realistic", "").strip()
        if tr and tr.isdigit():
            text_realistic_scores.append(int(tr))
        pp = row.get("pair_plausible", "").strip()
        if pp:
            pair_plausible_counts[pp] += 1

    n_annotated = sum(label_correct_counts.values())

    print("\n  Label correctness:")
    for status in ["Yes", "No", "Borderline"]:
        n   = label_correct_counts.get(status, 0)
        pct = n / n_annotated * 100 if n_annotated > 0 else 0
        print("    " + status + ": " + str(n) + " (" + str(round(pct, 1)) + "%)")

    if text_realistic_scores:
        avg_real = sum(text_realistic_scores) / len(text_realistic_scores)
        print("\n  Text realism (1-5 scale):")
        print("    Mean score: " + str(round(avg_real, 2)))
        print("    Samples rated >= 4: " +
              str(sum(1 for s in text_realistic_scores if s >= 4)) +
              " (" + str(round(
                  sum(1 for s in text_realistic_scores if s >= 4) /
                  len(text_realistic_scores) * 100, 1
              )) + "%)")

    if pair_plausible_counts:
        print("\n  Pair plausibility:")
        for status in ["Yes", "No", "Unsure"]:
            n   = pair_plausible_counts.get(status, 0)
            pct = n / n_annotated * 100 if n_annotated > 0 else 0
            print("    " + status + ": " + str(n) + " (" + str(round(pct, 1)) + "%)")

    # Gate G4: text realism >= 95%
    if text_realistic_scores:
        realistic_pct = (
            sum(1 for s in text_realistic_scores if s >= 3) /
            len(text_realistic_scores) * 100
        )
        g4_pass = realistic_pct >= 95
        print("\n  Gate G4 (text realism >= 95%): " +
              ("PASSED" if g4_pass else "FAILED") +
              " — " + str(round(realistic_pct, 1)) + "%")

    # Save JSON report
    report = {
        "total_annotated":    len(auto_labels),
        "kappa":              kappa,
        "interpretation":     interp,
        "target":             0.72,
        "gate_g10_passed":    target_pass,
        "per_class_agreement": per_class,
        "label_correct":      dict(label_correct_counts),
        "pair_plausible":     dict(pair_plausible_counts),
        "mean_text_realism":  round(
            sum(text_realistic_scores) / len(text_realistic_scores), 2
        ) if text_realistic_scores else None,
    }

    with open(REPORT_JSON, "w") as f:
        json.dump(report, f, indent=2)

    # Save text report
    lines = [
        "CAMCRA v2 — Manual Validation Report",
        "=" * 40,
        "Total annotated pairs: " + str(len(auto_labels)),
        "Cohen's Kappa:         " + str(kappa),
        "Interpretation:        " + interp,
        "Gate G10 (>= 0.72):    " + ("PASSED" if target_pass else "FAILED"),
        "",
        "Per-class agreement:",
    ]
    for label, pct in per_class.items():
        lines.append("  " + label + ": " + str(pct) + "%")

    with open(REPORT_TXT, "w") as f:
        f.write("\n".join(lines))

    print("\n  Reports saved:")
    print("    " + str(REPORT_JSON))
    print("    " + str(REPORT_TXT))
    print("=" * 55)


if __name__ == "__main__":
    main()
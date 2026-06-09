"""
verify.py — Verify all CAMCRA v2 files after each phase.
Usage: python3 data_generation/verify.py
"""

import json
import sys
from pathlib import Path
from collections import Counter

BASE = Path(__file__).parent.parent

LABEL_SET      = ["Safe", "Unsafe_Substitution",
                  "Unsafe_Overgeneralization", "Unsupported"]
TARGET_DIST    = {
    "Safe": 0.30, "Unsafe_Substitution": 0.25,
    "Unsafe_Overgeneralization": 0.20, "Unsupported": 0.25,
}
STRENGTH_VOCAB = ["Strong", "Moderate", "Limited",
                  "Insufficient", "Contradicted"]
RHET_VOCAB     = ["anecdotal", "therapeutic", "preventive",
                  "commercial", "substitution", "fear",
                  "overgeneralization"]
SEVERITY_VOCAB = ["mild", "moderate", "severe", "unspecified"]
ROLE_VOCAB     = ["First-line", "Adjunct", "Supportive",
                  "Experimental", "Not-recommended"]
POP_VOCAB      = ["Adults", "Elderly", "Pediatric", "Pregnant", "All"]
SEV_VOCAB      = ["Mild", "Mild-Moderate", "Moderate",
                  "Moderate-Severe", "Severe", "All"]
AUTH_VOCAB     = ["ADA", "ACC", "WHO", "NIH", "PubMed-Meta",
                  "PubMed-RCT", "Cochrane", "NICE", "Expert-Consensus"]
TEXT_MIN = 80
TEXT_MAX = 300


def p(status, label, note=""):
    tag = ("[" + status + "]").ljust(6)
    msg = "  " + tag + " " + label
    if note:
        msg += " — " + note
    print(msg)
    return status == "PASS"


def load_jsonl(path):
    if not path.exists():
        return None, "FILE NOT FOUND: " + str(path)
    rows = []
    with open(path) as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                return None, "JSON error line " + str(i) + ": " + str(e)
    return rows, None


def section(title):
    print("\n" + "=" * 55)
    print("  " + title)
    print("=" * 55)


# ── Phase 1 ────────────────────────────────────────────────────────────────────
def verify_evidence():
    section("Phase 1 — evidence_v2.jsonl")
    path = BASE / "data" / "generated" / "evidence_v2.jsonl"
    rows, err = load_jsonl(path)
    if err:
        p("FAIL", err)
        return False

    ok = True
    ok &= p("PASS" if len(rows) == 1200 else "FAIL",
            "Entry count", str(len(rows)))

    req = ["evidence_id", "intervention", "condition",
           "evidence_strength", "population", "severity",
           "role", "risk_notes", "authority",
           "safe_context", "unsafe_context"]
    ok &= p("PASS" if all(all(f in r for f in req) for r in rows) else "FAIL",
            "Required fields present")
    ok &= p("PASS" if all(r["evidence_strength"] in STRENGTH_VOCAB for r in rows) else "FAIL",
            "evidence_strength vocab")
    ok &= p("PASS" if all(r["role"] in ROLE_VOCAB for r in rows) else "FAIL",
            "role vocab")
    ok &= p("PASS" if all(r["population"] in POP_VOCAB for r in rows) else "FAIL",
            "population vocab")
    ok &= p("PASS" if all(r["severity"] in SEV_VOCAB for r in rows) else "FAIL",
            "severity vocab")
    ok &= p("PASS" if all(r["authority"] in AUTH_VOCAB for r in rows) else "FAIL",
            "authority vocab")

    ids = [r["evidence_id"] for r in rows]
    ok &= p("PASS" if len(ids) == len(set(ids)) else "FAIL",
            "No duplicate evidence_ids")

    print("  [INFO] Unique conditions:    " + str(len(set(r["condition"] for r in rows))))
    print("  [INFO] Unique interventions: " + str(len(set(r["intervention"] for r in rows))))
    return ok


# ── Phase 2 ────────────────────────────────────────────────────────────────────
def verify_knowledge_base():
    section("Phase 2 — knowledge_base.jsonl")
    path = BASE / "data" / "generated" / "knowledge_base.jsonl"
    rows, err = load_jsonl(path)
    if err:
        p("FAIL", err)
        return False

    ok = True
    ok &= p("PASS" if len(rows) >= 200 else "FAIL",
            "Min 200 pairs", str(len(rows)) + " pairs")

    req = ["pair_id", "intervention", "condition", "evidence_strength",
           "role", "safe_context", "unsafe_context",
           "substitution_risk", "overgeneralization_risk"]
    ok &= p("PASS" if all(all(f in r for f in req) for r in rows) else "FAIL",
            "Required fields present")

    sub_yes     = sum(1 for r in rows if r.get("substitution_risk") == "Yes")
    overgen_yes = sum(1 for r in rows if r.get("overgeneralization_risk") == "Yes")
    ok &= p("PASS" if sub_yes > 0 else "FAIL",
            "Has substitution_risk=Yes entries", str(sub_yes))
    ok &= p("PASS" if overgen_yes > 0 else "FAIL",
            "Has overgeneralization_risk=Yes entries", str(overgen_yes))

    required_conditions = [
        "Type 2 Diabetes", "Hypertension", "Depression",
        "Cancer", "Migraine", "Epilepsy", "PCOS", "Heart disease"
    ]
    conditions = set(r["condition"] for r in rows)
    missing    = [c for c in required_conditions if c not in conditions]
    ok &= p("PASS" if not missing else "FAIL",
            "Required conditions covered",
            "" if not missing else "Missing: " + str(missing))

    print("  [INFO] Total pairs:           " + str(len(rows)))
    print("  [INFO] Substitution risk Yes: " + str(sub_yes) +
          " (" + str(round(sub_yes / len(rows) * 100, 1)) + "%)")
    print("  [INFO] Overgen risk Yes:      " + str(overgen_yes) +
          " (" + str(round(overgen_yes / len(rows) * 100, 1)) + "%)")
    return ok


# ── Phase 3.1 ─────────────────────────────────────────────────────────────────
def verify_reddit_raw():
    section("Phase 3.1 — reddit_raw.jsonl (intermediate)")
    path = BASE / "data" / "raw" / "reddit_raw.jsonl"
    if not path.exists():
        p("SKIP", "Not yet generated — run scrape_reddit.py")
        return True

    rows, err = load_jsonl(path)
    if err:
        p("FAIL", err)
        return False

    ok = True
    ok &= p("PASS" if len(rows) > 0 else "FAIL",
            "Has posts", str(len(rows)) + " posts")

    req = ["reddit_id", "subreddit", "text"]
    ok &= p("PASS" if all(all(f in r for f in req) for r in rows) else "FAIL",
            "Required fields present")

    ids = [r["reddit_id"] for r in rows]
    ok &= p("PASS" if len(ids) == len(set(ids)) else "FAIL",
            "No duplicate reddit_ids")

    sub_counts = Counter(r["subreddit"] for r in rows)
    print("  [INFO] Total posts:  " + str(len(rows)))
    print("  [INFO] Subreddits:   " + str(len(sub_counts)))
    print("  [INFO] Top 5:")
    for sub, n in sub_counts.most_common(5):
        print("           r/" + sub + ": " + str(n))
    return ok


# ── Phase 3.2 ─────────────────────────────────────────────────────────────────
def verify_reddit_labelled():
    section("Phase 3.2 — reddit_labelled.jsonl (intermediate)")
    path = BASE / "data" / "raw" / "reddit_labelled.jsonl"
    if not path.exists():
        p("SKIP", "Not yet generated — run label_reddit.py")
        return True

    rows, err = load_jsonl(path)
    if err:
        p("FAIL", err)
        return False

    ok = True
    ok &= p("PASS" if len(rows) > 0 else "FAIL",
            "Has labelled samples", str(len(rows)))

    req = ["sample_id", "text", "label", "intervention", "condition",
           "substitution_flag", "evidence_strength",
           "rhetorical_type", "severity_context", "generation_method"]
    ok &= p("PASS" if all(all(f in r for f in req) for r in rows) else "FAIL",
            "Required fields present")
    ok &= p("PASS" if all(r["label"] in LABEL_SET for r in rows) else "FAIL",
            "All labels valid")

    bad_len = [r for r in rows if not (TEXT_MIN <= len(r["text"]) <= TEXT_MAX)]
    if bad_len:
        p("WARN", "Text lengths 80-300 chars",
          str(len(bad_len)) + " outliers (removed by build_dataset.py QC)")
    else:
        p("PASS", "Text lengths 80-300 chars", "all clean")

    sub_bad = sum(
        1 for r in rows
        if r["label"] == "Unsafe_Substitution" and r["substitution_flag"] != 1
    )
    ok &= p("PASS" if sub_bad == 0 else "FAIL",
            "Substitution flag consistency",
            "" if sub_bad == 0 else str(sub_bad) + " inconsistent")

    label_counts = Counter(r["label"] for r in rows)
    total = len(rows)
    print("  [INFO] Label distribution:")
    for label in LABEL_SET:
        n   = label_counts.get(label, 0)
        pct = n / total * 100 if total > 0 else 0
        print("           " + label + ": " + str(n) +
              " (" + str(round(pct, 1)) + "%)")
    return ok


# ── Phase 3.3 ─────────────────────────────────────────────────────────────────
def verify_synthetic():
    section("Phase 3.3 — synthetic_samples.jsonl (intermediate)")
    path = BASE / "data" / "raw" / "synthetic_samples.jsonl"
    if not path.exists():
        p("SKIP", "Not yet generated — run generate_synthetic.py")
        return True

    rows, err = load_jsonl(path)
    if err:
        p("FAIL", err)
        return False

    ok = True
    ok &= p("PASS" if len(rows) > 0 else "FAIL",
            "Has synthetic samples", str(len(rows)))
    ok &= p("PASS" if all(r.get("generation_method") == "augmented" for r in rows) else "FAIL",
            "All generation_method=augmented")

    bad_len = sum(1 for r in rows if not (TEXT_MIN <= len(r["text"]) <= TEXT_MAX))
    ok &= p("PASS" if bad_len == 0 else "FAIL",
            "Text lengths 80-300 chars",
            "" if bad_len == 0 else str(bad_len) + " outliers")
    ok &= p("PASS" if all(r["label"] in LABEL_SET for r in rows) else "FAIL",
            "All labels valid")

    label_counts = Counter(r["label"] for r in rows)
    total = len(rows)
    print("  [INFO] Synthetic label distribution:")
    for label in LABEL_SET:
        n   = label_counts.get(label, 0)
        pct = n / total * 100 if total > 0 else 0
        print("           " + label + ": " + str(n) +
              " (" + str(round(pct, 1)) + "%)")
    return ok


# ── Phase 3.4 ─────────────────────────────────────────────────────────────────
def verify_final_dataset():
    section("Phase 3.4 — Final Dataset Files")
    all_ok = True

    files = {
        "dataset_v2.jsonl":   BASE / "data" / "generated" / "dataset_v2.jsonl",
        "train.jsonl":        BASE / "data" / "processed"  / "train.jsonl",
        "val.jsonl":          BASE / "data" / "processed"  / "val.jsonl",
        "test.jsonl":         BASE / "data" / "processed"  / "test.jsonl",
        "dataset_card.md":    BASE / "data" / "generated"  / "dataset_card.md",
        "dataset_stats.json": BASE / "data" / "generated"  / "dataset_stats.json",
    }

    for name, path in files.items():
        if not path.exists():
            p("SKIP", name + " — not yet generated")
            continue

        print("\n  Checking " + name + "...")

        if name.endswith(".md"):
            content = path.read_text()
            all_ok &= p("PASS" if len(content) > 100 else "FAIL",
                        "Has content", str(len(content)) + " chars")
            continue

        if name.endswith(".json"):
            try:
                stats = json.loads(path.read_text())
                ok = "total" in stats and "labels" in stats
                all_ok &= p("PASS" if ok else "FAIL", "Valid JSON structure")
                if ok:
                    print("  [INFO] Total: " + str(stats.get("total")))
                    print("  [INFO] Real:  " + str(stats.get("real_count")))
                    print("  [INFO] Synth: " + str(stats.get("synth_count")))
            except Exception as e:
                p("FAIL", "JSON parse error: " + str(e))
                all_ok = False
            continue

        rows, err = load_jsonl(path)
        if err:
            p("FAIL", err)
            all_ok = False
            continue

        if name == "dataset_v2.jsonl":
            total = len(rows)
            all_ok &= p("PASS" if total >= 9800 else "FAIL",
                        "Total samples >= 9800", str(total))

            bad_len = sum(1 for r in rows if not (TEXT_MIN <= len(r["text"]) <= TEXT_MAX))
            all_ok &= p("PASS" if bad_len == 0 else "FAIL",
                        "All text lengths 80-300 chars",
                        "" if bad_len == 0 else str(bad_len) + " outliers")

            label_counts = Counter(r["label"] for r in rows)
            print("  [INFO] Label distribution vs target:")
            dist_ok = True
            for label in LABEL_SET:
                n      = label_counts.get(label, 0)
                pct    = n / total * 100 if total > 0 else 0
                target = TARGET_DIST[label] * 100
                gap    = abs(pct - target)
                ok     = gap <= 5
                if not ok:
                    dist_ok = False
                sym = "OK  " if ok else "WARN"
                print("    [" + sym + "] " + label + ": " + str(n) +
                      " (" + str(round(pct, 1)) + "%) target " + str(target) + "%")
            all_ok &= p("PASS" if dist_ok else "FAIL",
                        "Label distribution within 5% of target")

            splits = Counter(r["split"] for r in rows)
            all_ok &= p("PASS" if all(s in splits for s in ["train", "val", "test"]) else "FAIL",
                        "All splits assigned", str(dict(splits)))

            methods = Counter(r["generation_method"] for r in rows)
            print("  [INFO] Generation methods: " + str(dict(methods)))

        if name in ["train.jsonl", "val.jsonl", "test.jsonl"]:
            split_name = name.replace(".jsonl", "")
            all_ok &= p("PASS" if all(r.get("split") == split_name for r in rows) else "FAIL",
                        "All rows have correct split field")
            all_ok &= p("PASS" if len(rows) > 0 else "FAIL",
                        "File not empty", str(len(rows)) + " rows")
            bad_len = sum(1 for r in rows if not (TEXT_MIN <= len(r["text"]) <= TEXT_MAX))
            all_ok &= p("PASS" if bad_len == 0 else "FAIL",
                        "Text lengths 80-300 chars",
                        "" if bad_len == 0 else str(bad_len) + " outliers")

    return all_ok


# ── Phase 5 ────────────────────────────────────────────────────────────────────
def verify_kappa():
    section("Phase 5 — Manual Validation (kappa_report.json)")
    path = BASE / "data" / "validation" / "kappa_report.json"
    if not path.exists():
        p("SKIP", "Not yet generated — run auto_annotate_validation.py")
        return True
    try:
        report = json.loads(path.read_text())
        kappa  = report.get("kappa", 0)
        passed = report.get("gate_g10_passed", False)
        p("PASS" if passed else "FAIL",
          "Gate G10 — Cohen's Kappa >= 0.72",
          "kappa = " + str(kappa))
        print("  [INFO] Interpretation:  " + report.get("interpretation", ""))
        print("  [INFO] Annotated pairs: " + str(report.get("total_annotated", 0)))
        print("  [INFO] Method:          " + report.get("method", ""))
        return passed
    except Exception as e:
        p("FAIL", "Could not read kappa report: " + str(e))
        return False


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    print("\n" + "=" * 55)
    print("  CAMCRA v2 — File Verification")
    print("=" * 55)
    print("  NOTE: Phase 3.2 intermediate file shows WARN for")
    print("  length outliers — these are caught and removed by")
    print("  build_dataset.py QC. The final dataset is what counts.")

    results = {
        "Phase 1 — Evidence Base":     verify_evidence(),
        "Phase 2 — Knowledge Base":    verify_knowledge_base(),
        "Phase 3.1 — Reddit Raw":      verify_reddit_raw(),
        "Phase 3.2 — Reddit Labelled": verify_reddit_labelled(),
        "Phase 3.3 — Synthetic":       verify_synthetic(),
        "Phase 3.4 — Final Dataset":   verify_final_dataset(),
        "Phase 5 — Manual Validation": verify_kappa(),
    }

    print("\n" + "=" * 55)
    print("  SUMMARY")
    print("=" * 55)
    all_passed = True
    for phase, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print("  [" + status + "] " + phase)
        if not passed:
            all_passed = False

    print("\n  Overall: " + ("ALL CHECKS PASSED" if all_passed else "SOME CHECKS FAILED"))
    print("=" * 55)
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
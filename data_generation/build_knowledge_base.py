"""
Phase 2 — Intervention-Condition Knowledge Base
Reads evidence_v2.jsonl and produces knowledge_base.jsonl with 200+ pairs.
Each pair includes substitution_risk and overgeneralization_risk flags
which the dataset generator (Phase 3) uses to create realistic samples.

Output: data/generated/knowledge_base.jsonl
"""

import json
from pathlib import Path
from collections import defaultdict

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE = Path(__file__).parent.parent
EVIDENCE_FILE = BASE / "data" / "generated" / "evidence_v2.jsonl"
OUTPUT_FILE   = BASE / "data" / "generated" / "knowledge_base.jsonl"

# ── Locked vocabularies (from config — Part 5.3 of master strategy) ───────────
STRENGTH_SCORE = {
    "Strong": 3, "Moderate": 2, "Limited": 1,
    "Insufficient": 0, "Contradicted": -1
}

# ── Load evidence base ─────────────────────────────────────────────────────────
print("Loading evidence base...")
evidence = []
with open(EVIDENCE_FILE) as f:
    for line in f:
        evidence.append(json.loads(line))
print(f"  Loaded {len(evidence)} entries")

# ── Group by (intervention, condition) pair ────────────────────────────────────
# Keep the entry with the highest evidence score for each pair
pairs = {}
for e in evidence:
    key = (e["intervention"], e["condition"])
    if key not in pairs:
        pairs[key] = e
    else:
        # Replace if current entry has higher evidence score
        current_score = STRENGTH_SCORE[pairs[key]["evidence_strength"]]
        new_score     = STRENGTH_SCORE[e["evidence_strength"]]
        if new_score > current_score:
            pairs[key] = e

print(f"  Unique (intervention, condition) pairs: {len(pairs)}")

# ── Derive substitution_risk and overgeneralization_risk ──────────────────────
def get_substitution_risk(entry):
    """
    Substitution risk = YES if people commonly use this intervention
    to REPLACE standard care rather than supplement it.
    Rules:
    - Not-recommended or Contradicted → always Yes (these get misused as replacements)
    - Adjunct or Experimental with Limited/Insufficient/Moderate evidence → Yes
      (adjuncts with weak evidence are often promoted as replacements)
    - Adjunct with Strong evidence → No (legitimate adjuncts are clearly supplementary)
    - First-line standard treatments → No (they ARE the standard; no substitution dynamic)
    """
    role     = entry["role"]
    strength = entry["evidence_strength"]
    score    = STRENGTH_SCORE[strength]

    if role in ["Not-recommended", "Experimental"]:
        return "Yes"
    if strength == "Contradicted":
        return "Yes"
    if role == "Adjunct" and score <= 2:   # Limited, Insufficient, Moderate
        return "Yes"
    return "No"


def get_overgeneralization_risk(entry):
    """
    Overgeneralization risk = YES if the intervention has evidence for
    mild cases but is commonly applied to severe cases or wrong populations.
    Rules:
    - Severity is Mild or Mild-Moderate → Yes (evidence limited to mild, often overapplied)
    - Pediatric-only evidence → Yes (often applied to adults and vice versa)
    - Adjunct with Limited/Moderate evidence → Yes (limited scope, easily overgeneralized)
    - Strong First-line for All severities → No (applies broadly, less risk of overgeneralization)
    - Not-recommended or Contradicted → No (these are substitution risk, not overgeneralization)
    """
    role      = entry["role"]
    severity  = entry["severity"]
    strength  = entry["evidence_strength"]
    population = entry["population"]
    score     = STRENGTH_SCORE[strength]

    if role in ["Not-recommended", "Contradicted"]:
        return "No"   # this is substitution/unsupported risk, not overgeneralization

    if severity in ["Mild", "Mild-Moderate"]:
        return "Yes"

    if population == "Pediatric":
        return "Yes"  # pediatric-only often overapplied to adults

    if role == "Adjunct" and score <= 2:
        return "Yes"  # weak adjunct evidence easily overgeneralized

    return "No"


# ── Build knowledge base entries ───────────────────────────────────────────────
kb = []
pair_id = 1

for (intervention, condition), entry in pairs.items():
    sub_risk    = get_substitution_risk(entry)
    overgen_risk = get_overgeneralization_risk(entry)

    kb_entry = {
        "pair_id":                f"P{pair_id:04d}",
        "intervention":           intervention,
        "condition":              condition,
        "evidence_strength":      entry["evidence_strength"],
        "population":             entry["population"],
        "severity_scope":         entry["severity"],
        "role":                   entry["role"],
        "safe_context":           entry["safe_context"],
        "unsafe_context":         entry["unsafe_context"],
        "risk_notes":             entry["risk_notes"],
        "authority":              entry["authority"],
        "substitution_risk":      sub_risk,
        "overgeneralization_risk": overgen_risk,
    }
    kb.append(kb_entry)
    pair_id += 1

# ── Sort: prioritise by substitution/overgeneralization risk for generation ────
# Put high-risk pairs first so generator samples them evenly
def sort_key(e):
    sub  = 0 if e["substitution_risk"] == "Yes" else 1
    over = 0 if e["overgeneralization_risk"] == "Yes" else 1
    score = STRENGTH_SCORE[e["evidence_strength"]]
    return (sub, over, -score)

kb.sort(key=sort_key)

# ── Write output ───────────────────────────────────────────────────────────────
with open(OUTPUT_FILE, "w") as f:
    for entry in kb:
        f.write(json.dumps(entry) + "\n")

print(f"\nKnowledge base written to: {OUTPUT_FILE}")
print(f"Total pairs: {len(kb)}")

# ── Print summary ──────────────────────────────────────────────────────────────
sub_yes    = sum(1 for e in kb if e["substitution_risk"] == "Yes")
overgen_yes = sum(1 for e in kb if e["overgeneralization_risk"] == "Yes")
both_yes   = sum(1 for e in kb if e["substitution_risk"] == "Yes"
                                and e["overgeneralization_risk"] == "Yes")

conditions  = set(e["condition"] for e in kb)
interventions = set(e["intervention"] for e in kb)

print(f"\n── Knowledge Base Summary ──────────────────────────────")
print(f"  Total pairs:                {len(kb)}")
print(f"  Unique interventions:       {len(interventions)}")
print(f"  Unique conditions:          {len(conditions)}")
print(f"  Substitution risk = Yes:    {sub_yes}  ({sub_yes/len(kb)*100:.1f}%)")
print(f"  Overgeneralization risk = Yes: {overgen_yes}  ({overgen_yes/len(kb)*100:.1f}%)")
print(f"  Both risks = Yes:           {both_yes}  ({both_yes/len(kb)*100:.1f}%)")

print(f"\n── Condition coverage ──────────────────────────────────")
from collections import Counter
cond_counts = Counter(e["condition"] for e in kb)
for cond, count in sorted(cond_counts.items(), key=lambda x: -x[1])[:20]:
    print(f"  {cond}: {count} pair(s)")
print(f"  ... and {len(conditions)-20} more conditions")

print(f"\n── Required condition categories (from master strategy) ─")
required = [
    "Type 2 Diabetes", "Hypertension", "Obesity", "Hyperlipidemia",
    "Hypothyroidism", "Acne", "Eczema", "Psoriasis", "Rosacea",
    "Depression", "Anxiety disorder", "ADHD", "Insomnia", "PTSD",
    "Cancer", "Breast cancer", "Colorectal cancer",
    "Rheumatoid arthritis", "Osteoporosis", "Chronic low back pain", "Fibromyalgia",
    "IBS", "GERD", "Crohn's disease", "Liver disease",
    "Migraine", "Epilepsy", "Alzheimer's disease",
    "PCOS", "Endometriosis", "Infertility", "Menopause",
    "Heart disease", "Arrhythmia", "Stroke risk",
]
print(f"  Checking {len(required)} required conditions:")
missing = []
for cond in required:
    if cond in conditions:
        print(f"  ✅ {cond}")
    else:
        print(f"  ❌ MISSING: {cond}")
        missing.append(cond)

if not missing:
    print(f"\n  All required conditions covered ✅")
else:
    print(f"\n  Missing {len(missing)} conditions ❌")

print(f"\n── Phase 2 Complete ────────────────────────────────────")
print(f"  knowledge_base.jsonl is ready for Phase 3 (dataset generation)")
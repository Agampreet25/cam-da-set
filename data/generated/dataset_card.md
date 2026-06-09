# CAMCRA v2 Dataset

## Dataset Summary
CAMCRA v2 is a medical health claim dataset for conditional clinical
applicability classification. Unlike binary fact-checking datasets,
CAMCRA classifies *how* health advice is used — distinguishing safe
adjunct use from dangerous substitution of standard care.

## Task
4-class classification:
- **Safe**: Appropriate adjunct use with proper caveats
- **Unsafe_Substitution**: Replacing standard care with alternatives
- **Unsafe_Overgeneralization**: Applying mild-case advice to severe conditions
- **Unsupported**: No credible clinical evidence

## Dataset Statistics
- Total samples: 9868
- Real (Reddit-sourced): 209 (2.1%)
- Synthetic (template-augmented): 9659 (97.9%)
- Unique interventions: 915
- Unique conditions: 109
- Mean text length: 110 chars
- Train / Val / Test: 6910 / 1479 / 1479

## Label Distribution
| Label | Count | Percentage |
|-------|-------|------------|
| Safe | 2960 | 30.0% |
| Unsafe_Substitution | 2487 | 25.2% |
| Unsafe_Overgeneralization | 1968 | 19.9% |
| Unsupported | 2453 | 24.9% |

## Sample Schema
```json
{
  "sample_id": "S00001",
  "text": "raw forum-style text, 80-300 chars",
  "intervention": "canonical intervention name",
  "condition": "canonical condition name",
  "label": "Safe | Unsafe_Substitution | Unsafe_Overgeneralization | Unsupported",
  "substitution_flag": 0,
  "evidence_strength": "Strong | Moderate | Limited | Insufficient | Contradicted",
  "rhetorical_type": "anecdotal | therapeutic | substitution | fear | overgeneralization",
  "severity_context": "mild | moderate | severe | unspecified",
  "generation_method": "curated | augmented",
  "split": "train | val | test"
}
```

## Evidence Base
- 1,200 structured clinical evidence entries
- Sources: ADA, ACC, WHO, NIH, NICE, Cochrane, PubMed
- Locked vocabulary for all categorical fields

## Disclosure
Real samples were sourced from public Reddit health communities
(2019-2023, via Arctic Shift archive). Class distribution gaps were
addressed via template-based augmentation (generation_method=augmented).
All samples were validated against a structured clinical evidence base.

## Citation
```
@dataset{camcra_v2_2026,
  title = {CAMCRA v2: Conditional Clinical Applicability Dataset},
  year  = {2026},
  note  = {Dataset for conditional health claim classification}
}
```

## Date Created
2026-04-26
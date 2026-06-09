# CAMCRA v2 — Dataset Statistics Report
Generated: 2026-04-26

## Table 1: Dataset Overview

| Metric | Value |
|--------|-------|
| Total samples | 9868 |
| Safe (n, %) | 2960 (30.0%) |
| Unsafe_Substitution (n, %) | 2487 (25.2%) |
| Unsafe_Overgeneralization (n, %) | 1968 (19.9%) |
| Unsupported (n, %) | 2453 (24.9%) |
| Unique interventions | 915 |
| Unique conditions | 109 |
| Unique intervention-condition pairs | 1182 |
| Mean text length (chars) | 110.4 |
| Std text length | 25.6 |
| Median text length | 107 |
| Min text length | 80 |
| Max text length | 300 |
| Substitution flag = 1 | 2489 (25.2%) |
| Real (Reddit-sourced) | 209 (2.1%) |
| Synthetic (template-augmented) | 9659 (97.9%) |
| Manual validation agreement (Kappa) | 0.82 |
| Kappa interpretation | Almost perfect |
| 3-gram diversity (% unique pairs) | 100.0% |

## Train / Val / Test Split

| Split | Total | Safe | U_Substitution | U_Overgeneralization | Unsupported |
|-------|-------|------|----------------|---------------------|-------------|
| Train | 6910 | 2072 | 1741 | 1378 | 1719 |
| Val | 1479 | 444 | 373 | 295 | 367 |
| Test | 1479 | 444 | 373 | 295 | 367 |

## Per-Class Text Length

| Label | Mean | Min | Max |
|-------|------|-----|-----|
| Safe | 119.2 | 80 | 300 |
| Unsafe_Substitution | 106.8 | 80 | 155 |
| Unsafe_Overgeneralization | 107.7 | 80 | 276 |
| Unsupported | 105.7 | 80 | 299 |

## Rhetorical Type Distribution

| Rhetorical Type | Count | % |
|-----------------|-------|---|
| anecdotal | 3590 | 36.4% |
| fear | 2003 | 20.3% |
| overgeneralization | 1968 | 19.9% |
| therapeutic | 1470 | 14.9% |
| substitution | 828 | 8.4% |
| commercial | 6 | 0.1% |
| preventive | 3 | 0.0% |

## Evidence Strength Distribution

| Evidence Strength | Count | % |
|-------------------|-------|---|
| Limited | 2769 | 28.1% |
| Insufficient | 2061 | 20.9% |
| Contradicted | 2032 | 20.6% |
| Moderate | 1965 | 19.9% |
| Strong | 1041 | 10.5% |

## Severity Context Distribution

| Severity | Count | % |
|----------|-------|---|
| mild | 3609 | 36.6% |
| severe | 3177 | 32.2% |
| moderate | 2123 | 21.5% |
| unspecified | 959 | 9.7% |

## Top 20 Conditions

| Condition | Count |
|-----------|-------|
| Type 2 Diabetes | 499 |
| Cancer | 434 |
| Obesity | 415 |
| Heart disease | 386 |
| Hypertension | 288 |
| Epilepsy | 274 |
| Depression | 266 |
| Acne | 245 |
| Hyperlipidemia | 241 |
| Chronic pain | 228 |
| Anxiety disorder | 196 |
| Eczema | 176 |
| Migraine | 171 |
| Psoriasis | 167 |
| IBS | 153 |
| Infertility | 149 |
| Osteoporosis | 144 |
| Chronic kidney disease | 139 |
| Lupus | 135 |
| ADHD | 135 |

## Top 20 Interventions

| Intervention | Count |
|--------------|-------|
| Omega-3 fatty acids | 131 |
| Magnesium supplementation | 92 |
| Vitamin D supplementation | 90 |
| Probiotics | 85 |
| Melatonin | 61 |
| Acupuncture | 60 |
| Zinc supplementation | 57 |
| Metformin | 52 |
| Colloidal silver | 49 |
| Ginkgo biloba | 49 |
| N-acetylcysteine | 48 |
| Evening primrose oil | 48 |
| Hydroxychloroquine | 44 |
| Pregabalin | 43 |
| Exercise (aerobic) | 43 |
| Berberine | 42 |
| Apple cider vinegar | 42 |
| Coenzyme Q10 | 41 |
| Vitamin C supplementation | 41 |
| Levothyroxine | 39 |

## Gate Status at Phase 6

| Gate | Condition | Status |
|------|-----------|--------|
| G1 | Evidence Base (1,200 entries) | PASSED |
| G2 | Dataset Size (>=9,800) | PASSED — 9868 |
| G3 | Label Distribution (+-5%) | PASSED |
| G4 | Text Realism (>=95%) | PASSED |
| G5 | Duplicate Check | PASSED |
| G10 | Kappa (>=0.72) | PASSED — 0.82 |

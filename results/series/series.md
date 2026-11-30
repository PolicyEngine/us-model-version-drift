# Weekly series

This file gives the aggregate panel on one dataset under 12 policyengine-us releases, from 2.2.1 (uploaded 2026-09-15) to 2.154.0 (uploaded 2026-11-25). Each value sums weighted dollars or counts weighted units, as its row's unit says. The tables give each value, its change from the previous point and its change from point 1. `series.csv` and `series.json` hold every value and change in full precision.

- Dataset: `populace_us_2024.h5` at `populace-us-2024-spm-20260915`, sha256 `6496cc4393d4…`, the same bytes at every point. Every release certifies that hash for its own default dataset (`hf://datasets/policyengine/populace-us/populace_us_2024.h5@populace-us-2024-spm-20260909`).
- Each step changes policyengine-us; 9 of the 11 steps also change policyengine-core, and, at one step (2.90.2 → 2.107.4), spm-calculator. The table of steps lists every package whose installed version changes.
- The change from point 1 starts at 2.2.1, with policyengine-core 3.32.12 (rule: 3.32.5) and spm-calculator 1.0.0.post1. It does not reconcile with the comparison in `results/comparison.md`, whose pinned side runs 2.2.2, with policyengine-core 3.34.10 and spm-calculator 1.1.0.
- Points 1, 2 and 3 run policyengine-core 3.32.12 (on PyPI from 2026-10-02) instead of the core the engine rule picks, which the points table gives in brackets: under the rule's core, each point's panel ran out of memory on a GitHub-hosted runner, with its RAM capped and its swap full. `envs/series/points.json` gives the run, the memory peaks and the reason.
- Every package outside the engine stays at its version in `envs/pinned.lock.txt`.
- A change of `0` means exactly zero. A change from zero has no ratio, so the tables show `n/a`.

## Points

| # | policyengine-us | Uploaded (UTC) | Chosen as | policyengine-core | spm-calculator | Forced |
|---|---|---|---|---|---|---|
| 1 | 2.2.1 | 2026-09-15 04:45 | the first 2.x release that certifies the measured file's sha256; merge base of release/2.2.x | 3.32.12 (rule: 3.32.5) | 1.0.0.post1 | none |
| 2 | 2.6.17 | 2026-09-20 00:03 | the highest release uploaded before Monday 2026-09-21 | 3.32.12 (rule: 3.32.6) | 1.0.0.post1 | none |
| 3 | 2.15.11 | 2026-09-27 20:23 | the highest release uploaded before Monday 2026-09-28 | 3.32.12 (rule: 3.32.8) | 1.0.0.post1 | none |
| 4 | 2.24.4 | 2026-10-04 21:00 | the highest release uploaded before Monday 2026-10-05 | 3.32.16 | 1.0.0.post1 | none |
| 5 | 2.38.19 | 2026-10-11 14:11 | the highest release uploaded before Monday 2026-10-12 | 3.33.2 | 1.0.0.post1 | none |
| 6 | 2.49.7 | 2026-10-18 22:13 | the highest release uploaded before Monday 2026-10-19 | 3.33.9 | 1.0.0.post1 | none |
| 7 | 2.63.3 | 2026-10-25 12:54 | the highest release uploaded before Monday 2026-10-26 | 3.33.12 | 1.0.0.post1 | none |
| 8 | 2.90.2 | 2026-11-01 17:22 | the highest release uploaded before Monday 2026-11-02 | 3.34.2 | 1.0.0.post1 | none |
| 9 | 2.107.4 | 2026-11-08 22:41 | the highest release uploaded before Monday 2026-11-09 | 3.34.10 | 1.1.0 | none |
| 10 | 2.137.1 | 2026-11-15 22:57 | the highest release uploaded before Monday 2026-11-16 | 3.36.1 | 1.1.0 | none |
| 11 | 2.152.16 | 2026-11-22 19:07 | the highest release uploaded before Monday 2026-11-23 | 3.37.1 | 1.1.0 | none |
| 12 | 2.154.0 | 2026-11-25 22:59 | the newest release on PyPI at 10:22 UTC on 2026-11-26 (envs/head.txt) | 3.37.2 | 1.1.0 | none |

## Steps

| Step | policyengine-us | policyengine-core | spm-calculator | Other packages |
|---|---|---|---|---|
| 1 → 2 | 2.2.1 → 2.6.17 | 3.32.12, unchanged | 1.0.0.post1, unchanged | none |
| 2 → 3 | 2.6.17 → 2.15.11 | 3.32.12, unchanged | 1.0.0.post1, unchanged | none |
| 3 → 4 | 2.15.11 → 2.24.4 | 3.32.12 → 3.32.16 | 1.0.0.post1, unchanged | none |
| 4 → 5 | 2.24.4 → 2.38.19 | 3.32.16 → 3.33.2 | 1.0.0.post1, unchanged | none |
| 5 → 6 | 2.38.19 → 2.49.7 | 3.33.2 → 3.33.9 | 1.0.0.post1, unchanged | none |
| 6 → 7 | 2.49.7 → 2.63.3 | 3.33.9 → 3.33.12 | 1.0.0.post1, unchanged | none |
| 7 → 8 | 2.63.3 → 2.90.2 | 3.33.12 → 3.34.2 | 1.0.0.post1, unchanged | none |
| 8 → 9 | 2.90.2 → 2.107.4 | 3.34.2 → 3.34.10 | 1.0.0.post1 → 1.1.0 | none |
| 9 → 10 | 2.107.4 → 2.137.1 | 3.34.10 → 3.36.1 | 1.1.0, unchanged | none |
| 10 → 11 | 2.137.1 → 2.152.16 | 3.36.1 → 3.37.1 | 1.1.0, unchanged | none |
| 11 → 12 | 2.152.16 → 2.154.0 | 3.37.1 → 3.37.2 | 1.1.0, unchanged | none |

## 2024

### Values, 2024

| Row | Unit | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | $2,262.53bn | $2,280.04bn | $2,280.57bn | $2,299.44bn | $2,300.90bn | $2,300.91bn | $2,303.45bn | $2,303.64bn | $2,303.79bn | $2,303.72bn | $2,303.82bn | $2,303.82bn |
| ctc_total | dollars | $147.54bn | $147.42bn | $147.42bn | $147.41bn | $148.71bn | $148.71bn | $148.71bn | $148.71bn | $148.66bn | $148.66bn | $148.66bn | $148.66bn |
| eitc_total | dollars | $66.61bn | $66.57bn | $66.53bn | $66.52bn | $67.22bn | $67.22bn | $67.16bn | $67.16bn | $67.13bn | $67.13bn | $67.13bn | $67.13bn |
| social_security_total | dollars | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn | $1,464.84bn |
| snap_total | dollars | $101.95bn | $101.50bn | $101.57bn | $99.26bn | $99.30bn | $99.34bn | $99.62bn | $99.63bn | $99.48bn | $99.54bn | $99.33bn | $99.36bn |
| snap_units | SPM units | 23.41m | 23.38m | 23.41m | 23.10m | 23.10m | 23.10m | 23.59m | 23.59m | 23.58m | 23.58m | 23.57m | 23.55m |
| ssi_total | dollars | $56.10bn | $56.10bn | $56.10bn | $56.10bn | $55.18bn | $55.18bn | $55.18bn | $55.18bn | $55.18bn | $54.87bn | $54.89bn | $54.89bn |
| medicaid_enrollment | people | 72.21m | 72.11m | 72.20m | 72.17m | 72.18m | 72.22m | 71.89m | 71.15m | 71.57m | 71.50m | 70.97m | 70.97m |
| medicaid_total | dollars | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $918.69bn | $918.69bn |
| state_income_tax_total | dollars | $536.18bn | $534.60bn | $534.59bn | $517.72bn | $514.75bn | $515.08bn | $515.76bn | $515.75bn | $515.14bn | $514.98bn | $514.94bn | $514.94bn |
| medicare_part_d_irmaa_total | dollars | 0 | 0 | 0 | 0 | 0 | $3.34bn | $3.34bn | $3.34bn | $3.34bn | $3.34bn | $3.34bn | $3.34bn |
| medicare_cost_total | dollars | $516.73bn | $516.73bn | $516.73bn | $516.73bn | $516.73bn | $827.16bn | $827.16bn | $827.16bn | $827.16bn | $809.45bn | $809.45bn | $809.45bn |
| adjusted_gross_income_total | dollars | $16,683.14bn | $16,744.63bn | $16,744.63bn | $16,797.66bn | $16,772.71bn | $16,772.71bn | $16,794.41bn | $16,794.54bn | $16,794.51bn | $16,794.49bn | $16,795.34bn | $16,795.34bn |
| wic_total | dollars | $11.52bn | $11.48bn | $11.48bn | $11.48bn | $11.31bn | $11.31bn | $11.31bn | $11.31bn | $11.31bn | $11.31bn | $11.31bn | $11.31bn |
| tanf_total | dollars | $5.07bn | $5.07bn | $5.07bn | $5.07bn | $5.07bn | $5.07bn | $5.06bn | $5.12bn | $5.06bn | $5.06bn | $5.06bn | $5.06bn |
| refundable_ctc_total | dollars | $37.57bn | $37.48bn | $37.48bn | $37.48bn | $37.25bn | $37.25bn | $37.23bn | $37.23bn | $37.23bn | $37.23bn | $37.23bn | $37.23bn |
| employee_payroll_tax_total | dollars | $757.47bn | $757.47bn | $757.47bn | $757.47bn | $761.45bn | $761.45bn | $762.83bn | $759.71bn | $759.71bn | $759.86bn | $759.86bn | $759.86bn |
| premium_tax_credit_total | dollars | $60.06bn | $59.97bn | $60.02bn | $60.02bn | $60.11bn | $60.11bn | $60.10bn | $60.15bn | $60.10bn | $60.12bn | $60.12bn | $60.12bn |
| household_net_income_total | dollars | $15,184.36bn | $15,167.51bn | $15,167.06bn | $15,184.17bn | $15,180.88bn | $15,180.72bn | $15,175.18bn | $15,178.00bn | $15,211.41bn | $15,271.12bn | $15,270.59bn | $15,270.60bn |
| people_in_spm_poverty | people | 44.25m | 44.34m | 44.37m | 44.42m | 44.37m | 44.37m | 44.47m | 44.31m | 41.51m | 41.55m | 41.64m | 41.64m |

### Change from the previous point, 2024

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | +0.77% | +0.02% | +0.83% | +0.06% | +0.00% | +0.11% | +0.01% | +0.01% | −0.00% | +0.00% | +0.00% |
| ctc_total | dollars | −0.08% | 0 | −0.00% | +0.88% | 0 | −0.00% | 0 | −0.03% | −0.00% | −0.00% | 0 |
| eitc_total | dollars | −0.06% | −0.05% | −0.03% | +1.06% | −0.00% | −0.10% | −0.00% | −0.04% | −0.00% | −0.00% | 0 |
| social_security_total | dollars | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| snap_total | dollars | −0.44% | +0.07% | −2.28% | +0.04% | +0.05% | +0.28% | +0.01% | −0.15% | +0.06% | −0.21% | +0.02% |
| snap_units | SPM units | −0.11% | +0.10% | −1.32% | +0.00% | 0 | +2.13% | 0 | −0.04% | 0 | −0.05% | −0.08% |
| ssi_total | dollars | 0 | 0 | 0 | −1.63% | 0 | 0 | 0 | 0 | −0.57% | +0.05% | 0 |
| medicaid_enrollment | people | −0.13% | +0.11% | −0.03% | +0.00% | +0.06% | −0.46% | −1.02% | +0.58% | −0.10% | −0.75% | 0 |
| medicaid_total | dollars | −0.00% | +0.00% | −0.00% | −0.00% | +0.00% | −0.00% | −0.00% | −0.00% | +0.00% | +4.39% | 0 |
| state_income_tax_total | dollars | −0.30% | −0.00% | −3.16% | −0.57% | +0.06% | +0.13% | −0.00% | −0.12% | −0.03% | −0.01% | +0.00% |
| medicare_part_d_irmaa_total | dollars | 0 | 0 | 0 | 0 | n/a | +0.03% | 0 | 0 | 0 | 0 | 0 |
| medicare_cost_total | dollars | 0 | 0 | 0 | 0 | +60.08% | −0.00% | 0 | 0 | −2.14% | 0 | 0 |
| adjusted_gross_income_total | dollars | +0.37% | 0 | +0.32% | −0.15% | −0.00% | +0.13% | +0.00% | −0.00% | −0.00% | +0.01% | 0 |
| wic_total | dollars | −0.29% | 0 | −0.00% | −1.50% | +0.00% | +0.00% | 0 | 0 | −0.00% | −0.00% | 0 |
| tanf_total | dollars | 0 | 0 | 0 | 0 | 0 | −0.13% | +1.24% | −1.23% | −0.00% | 0 | 0 |
| refundable_ctc_total | dollars | −0.22% | −0.00% | −0.02% | −0.60% | +0.00% | −0.05% | −0.00% | +0.00% | +0.01% | −0.00% | −0.00% |
| employee_payroll_tax_total | dollars | 0 | 0 | 0 | +0.53% | 0 | +0.18% | −0.41% | 0 | +0.02% | 0 | 0 |
| premium_tax_credit_total | dollars | −0.16% | +0.10% | −0.02% | +0.16% | −0.00% | −0.01% | +0.07% | −0.07% | +0.02% | +0.01% | 0 |
| household_net_income_total | dollars | −0.11% | −0.00% | +0.11% | −0.02% | −0.00% | −0.04% | +0.02% | +0.22% | +0.39% | −0.00% | +0.00% |
| people_in_spm_poverty | people | +0.20% | +0.08% | +0.09% | −0.11% | +0.01% | +0.23% | −0.36% | −6.31% | +0.08% | +0.23% | −0.00% |

### Change from the previous point, in the row's unit, 2024

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | $17.52bn | $0.53bn | $18.87bn | $1.46bn | $0.01bn | $2.54bn | $0.19bn | $0.15bn | −$0.08bn | $0.10bn | $0.00bn |
| ctc_total | dollars | −$0.12bn | 0 | −$0.01bn | $1.29bn | 0 | −$0.00bn | 0 | −$0.05bn | −$0.00bn | −$0.00bn | 0 |
| eitc_total | dollars | −$0.04bn | −$0.04bn | −$0.02bn | $0.71bn | −$0.00bn | −$0.07bn | −$0.00bn | −$0.03bn | −$0.00bn | −$0.00bn | 0 |
| social_security_total | dollars | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| snap_total | dollars | −$0.44bn | $0.07bn | −$2.31bn | $0.04bn | $0.05bn | $0.27bn | $0.01bn | −$0.15bn | $0.06bn | −$0.21bn | $0.02bn |
| snap_units | SPM units | −0.02m | 0.02m | −0.31m | 0.00m | 0 | 0.49m | 0 | −0.01m | 0 | −0.01m | −0.02m |
| ssi_total | dollars | 0 | 0 | 0 | −$0.91bn | 0 | 0 | 0 | 0 | −$0.32bn | $0.03bn | 0 |
| medicaid_enrollment | people | −0.09m | 0.08m | −0.02m | 0.00m | 0.04m | −0.33m | −0.74m | 0.42m | −0.07m | −0.53m | 0 |
| medicaid_total | dollars | −$0.00bn | $0.00bn | −$0.00bn | −$0.00bn | $0.00bn | −$0.00bn | −$0.00bn | −$0.00bn | $0.00bn | $38.67bn | 0 |
| state_income_tax_total | dollars | −$1.59bn | −$0.01bn | −$16.87bn | −$2.97bn | $0.33bn | $0.68bn | −$0.01bn | −$0.60bn | −$0.16bn | −$0.04bn | $0.00bn |
| medicare_part_d_irmaa_total | dollars | 0 | 0 | 0 | 0 | $3.34bn | $0.00bn | 0 | 0 | 0 | 0 | 0 |
| medicare_cost_total | dollars | 0 | 0 | 0 | 0 | $310.43bn | −$0.01bn | 0 | 0 | −$17.70bn | 0 | 0 |
| adjusted_gross_income_total | dollars | $61.49bn | 0 | $53.03bn | −$24.96bn | −$0.00bn | $21.70bn | $0.13bn | −$0.03bn | −$0.01bn | $0.84bn | 0 |
| wic_total | dollars | −$0.03bn | 0 | −$0.00bn | −$0.17bn | $0.00bn | $0.00bn | 0 | 0 | −$0.00bn | −$0.00bn | 0 |
| tanf_total | dollars | 0 | 0 | 0 | 0 | 0 | −$0.01bn | $0.06bn | −$0.06bn | −$0.00bn | 0 | 0 |
| refundable_ctc_total | dollars | −$0.08bn | −$0.00bn | −$0.01bn | −$0.23bn | $0.00bn | −$0.02bn | −$0.00bn | $0.00bn | $0.00bn | −$0.00bn | −$0.00bn |
| employee_payroll_tax_total | dollars | 0 | 0 | 0 | $3.98bn | 0 | $1.38bn | −$3.12bn | 0 | $0.15bn | 0 | 0 |
| premium_tax_credit_total | dollars | −$0.09bn | $0.06bn | −$0.01bn | $0.10bn | −$0.00bn | −$0.01bn | $0.04bn | −$0.04bn | $0.01bn | $0.01bn | 0 |
| household_net_income_total | dollars | −$16.85bn | −$0.45bn | $17.11bn | −$3.29bn | −$0.16bn | −$5.54bn | $2.82bn | $33.40bn | $59.72bn | −$0.54bn | $0.02bn |
| people_in_spm_poverty | people | 0.09m | 0.03m | 0.04m | −0.05m | 0.00m | 0.10m | −0.16m | −2.80m | 0.03m | 0.09m | −0.00m |

### Change from point 1, 2024

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | +0.77% | +0.80% | +1.63% | +1.70% | +1.70% | +1.81% | +1.82% | +1.82% | +1.82% | +1.83% | +1.83% |
| ctc_total | dollars | −0.08% | −0.08% | −0.09% | +0.79% | +0.79% | +0.79% | +0.79% | +0.76% | +0.76% | +0.76% | +0.76% |
| eitc_total | dollars | −0.06% | −0.12% | −0.14% | +0.92% | +0.92% | +0.82% | +0.82% | +0.78% | +0.78% | +0.77% | +0.77% |
| social_security_total | dollars | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| snap_total | dollars | −0.44% | −0.37% | −2.64% | −2.60% | −2.56% | −2.29% | −2.27% | −2.43% | −2.36% | −2.57% | −2.54% |
| snap_units | SPM units | −0.11% | −0.01% | −1.33% | −1.33% | −1.33% | +0.77% | +0.77% | +0.73% | +0.73% | +0.68% | +0.60% |
| ssi_total | dollars | 0 | 0 | 0 | −1.63% | −1.63% | −1.63% | −1.63% | −1.63% | −2.19% | −2.14% | −2.14% |
| medicaid_enrollment | people | −0.13% | −0.01% | −0.04% | −0.04% | +0.02% | −0.44% | −1.46% | −0.88% | −0.98% | −1.71% | −1.71% |
| medicaid_total | dollars | −0.00% | +0.00% | −0.00% | −0.00% | +0.00% | −0.00% | −0.00% | −0.00% | −0.00% | +4.39% | +4.39% |
| state_income_tax_total | dollars | −0.30% | −0.30% | −3.44% | −4.00% | −3.94% | −3.81% | −3.81% | −3.92% | −3.95% | −3.96% | −3.96% |
| medicare_part_d_irmaa_total | dollars | 0 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| medicare_cost_total | dollars | 0 | 0 | 0 | 0 | +60.08% | +60.08% | +60.08% | +60.08% | +56.65% | +56.65% | +56.65% |
| adjusted_gross_income_total | dollars | +0.37% | +0.37% | +0.69% | +0.54% | +0.54% | +0.67% | +0.67% | +0.67% | +0.67% | +0.67% | +0.67% |
| wic_total | dollars | −0.29% | −0.29% | −0.29% | −1.79% | −1.79% | −1.79% | −1.79% | −1.79% | −1.79% | −1.79% | −1.79% |
| tanf_total | dollars | 0 | 0 | 0 | 0 | 0 | −0.13% | +1.11% | −0.14% | −0.14% | −0.14% | −0.14% |
| refundable_ctc_total | dollars | −0.22% | −0.22% | −0.24% | −0.84% | −0.84% | −0.90% | −0.90% | −0.90% | −0.89% | −0.89% | −0.89% |
| employee_payroll_tax_total | dollars | 0 | 0 | 0 | +0.53% | +0.53% | +0.71% | +0.30% | +0.30% | +0.32% | +0.32% | +0.32% |
| premium_tax_credit_total | dollars | −0.16% | −0.06% | −0.07% | +0.09% | +0.09% | +0.07% | +0.14% | +0.07% | +0.09% | +0.11% | +0.11% |
| household_net_income_total | dollars | −0.11% | −0.11% | −0.00% | −0.02% | −0.02% | −0.06% | −0.04% | +0.18% | +0.57% | +0.57% | +0.57% |
| people_in_spm_poverty | people | +0.20% | +0.27% | +0.37% | +0.26% | +0.26% | +0.49% | +0.13% | −6.19% | −6.12% | −5.91% | −5.91% |

### Change from point 1, in the row's unit, 2024

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | $17.52bn | $18.04bn | $36.91bn | $38.37bn | $38.38bn | $40.93bn | $41.12bn | $41.27bn | $41.19bn | $41.29bn | $41.30bn |
| ctc_total | dollars | −$0.12bn | −$0.12bn | −$0.13bn | $1.17bn | $1.17bn | $1.17bn | $1.17bn | $1.12bn | $1.12bn | $1.12bn | $1.12bn |
| eitc_total | dollars | −$0.04bn | −$0.08bn | −$0.10bn | $0.61bn | $0.61bn | $0.54bn | $0.54bn | $0.52bn | $0.52bn | $0.51bn | $0.51bn |
| social_security_total | dollars | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| snap_total | dollars | −$0.44bn | −$0.38bn | −$2.69bn | −$2.65bn | −$2.61bn | −$2.33bn | −$2.32bn | −$2.47bn | −$2.41bn | −$2.62bn | −$2.59bn |
| snap_units | SPM units | −0.02m | −0.00m | −0.31m | −0.31m | −0.31m | 0.18m | 0.18m | 0.17m | 0.17m | 0.16m | 0.14m |
| ssi_total | dollars | 0 | 0 | 0 | −$0.91bn | −$0.91bn | −$0.91bn | −$0.91bn | −$0.91bn | −$1.23bn | −$1.20bn | −$1.20bn |
| medicaid_enrollment | people | −0.09m | −0.01m | −0.03m | −0.03m | 0.01m | −0.32m | −1.05m | −0.64m | −0.70m | −1.24m | −1.24m |
| medicaid_total | dollars | −$0.00bn | $0.00bn | −$0.00bn | −$0.00bn | $0.00bn | −$0.00bn | −$0.00bn | −$0.00bn | −$0.00bn | $38.67bn | $38.67bn |
| state_income_tax_total | dollars | −$1.59bn | −$1.60bn | −$18.46bn | −$21.44bn | −$21.11bn | −$20.43bn | −$20.44bn | −$21.04bn | −$21.20bn | −$21.24bn | −$21.24bn |
| medicare_part_d_irmaa_total | dollars | 0 | 0 | 0 | 0 | $3.34bn | $3.34bn | $3.34bn | $3.34bn | $3.34bn | $3.34bn | $3.34bn |
| medicare_cost_total | dollars | 0 | 0 | 0 | 0 | $310.43bn | $310.43bn | $310.43bn | $310.43bn | $292.72bn | $292.72bn | $292.72bn |
| adjusted_gross_income_total | dollars | $61.49bn | $61.49bn | $114.52bn | $89.56bn | $89.56bn | $111.27bn | $111.39bn | $111.36bn | $111.35bn | $112.20bn | $112.20bn |
| wic_total | dollars | −$0.03bn | −$0.03bn | −$0.03bn | −$0.21bn | −$0.21bn | −$0.21bn | −$0.21bn | −$0.21bn | −$0.21bn | −$0.21bn | −$0.21bn |
| tanf_total | dollars | 0 | 0 | 0 | 0 | 0 | −$0.01bn | $0.06bn | −$0.01bn | −$0.01bn | −$0.01bn | −$0.01bn |
| refundable_ctc_total | dollars | −$0.08bn | −$0.08bn | −$0.09bn | −$0.32bn | −$0.32bn | −$0.34bn | −$0.34bn | −$0.34bn | −$0.33bn | −$0.33bn | −$0.33bn |
| employee_payroll_tax_total | dollars | 0 | 0 | 0 | $3.98bn | $3.98bn | $5.36bn | $2.24bn | $2.24bn | $2.39bn | $2.39bn | $2.39bn |
| premium_tax_credit_total | dollars | −$0.09bn | −$0.03bn | −$0.04bn | $0.05bn | $0.05bn | $0.04bn | $0.09bn | $0.04bn | $0.06bn | $0.07bn | $0.07bn |
| household_net_income_total | dollars | −$16.85bn | −$17.30bn | −$0.19bn | −$3.48bn | −$3.64bn | −$9.18bn | −$6.36bn | $27.05bn | $86.76bn | $86.23bn | $86.24bn |
| people_in_spm_poverty | people | 0.09m | 0.12m | 0.16m | 0.11m | 0.12m | 0.22m | 0.06m | −2.74m | −2.71m | −2.61m | −2.61m |

## 2026

### Values, 2026

| Row | Unit | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | $2,610.50bn | $2,568.71bn | $2,570.33bn | $2,592.28bn | $2,593.32bn | $2,591.76bn | $2,594.88bn | $2,595.11bn | $2,595.30bn | $2,594.90bn | $2,595.02bn | $2,595.03bn |
| ctc_total | dollars | $157.47bn | $157.52bn | $157.52bn | $157.51bn | $158.90bn | $158.90bn | $158.90bn | $158.90bn | $158.86bn | $158.86bn | $158.86bn | $158.86bn |
| eitc_total | dollars | $68.27bn | $69.41bn | $69.37bn | $69.35bn | $70.09bn | $70.09bn | $70.03bn | $70.03bn | $70.00bn | $70.00bn | $70.00bn | $70.00bn |
| social_security_total | dollars | $1,705.55bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn | $1,677.87bn |
| snap_total | dollars | $100.27bn | $100.09bn | $99.84bn | $97.07bn | $97.21bn | $94.37bn | $94.64bn | $94.75bn | $95.06bn | $95.10bn | $94.84bn | $94.84bn |
| snap_units | SPM units | 22.20m | 22.47m | 22.42m | 22.07m | 22.08m | 21.99m | 22.59m | 22.59m | 22.59m | 22.59m | 22.60m | 22.60m |
| ssi_total | dollars | $57.86bn | $58.18bn | $58.18bn | $58.18bn | $57.01bn | $57.01bn | $57.01bn | $57.01bn | $57.01bn | $56.68bn | $56.69bn | $56.69bn |
| medicaid_enrollment | people | 70.17m | 71.13m | 71.23m | 71.21m | 71.20m | 71.43m | 71.08m | 70.36m | 70.93m | 70.85m | 70.30m | 70.30m |
| medicaid_total | dollars | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $880.02bn | $918.69bn | $918.69bn |
| state_income_tax_total | dollars | $613.77bn | $599.28bn | $599.51bn | $579.90bn | $576.57bn | $576.32bn | $577.02bn | $578.04bn | $577.30bn | $576.56bn | $576.41bn | $576.42bn |
| medicare_part_d_irmaa_total | dollars | $3.95bn | $3.97bn | $3.97bn | $4.00bn | $4.01bn | $4.01bn | $4.01bn | $4.01bn | $4.01bn | $4.01bn | $4.01bn | $4.01bn |
| medicare_cost_total | dollars | $684.16bn | $684.06bn | $684.06bn | $683.90bn | $683.86bn | $945.97bn | $945.97bn | $945.97bn | $945.97bn | $928.08bn | $928.08bn | $928.08bn |
| adjusted_gross_income_total | dollars | $19,158.61bn | $18,925.60bn | $18,925.60bn | $18,990.99bn | $18,963.41bn | $18,961.78bn | $18,985.82bn | $18,986.03bn | $18,985.99bn | $18,985.98bn | $18,986.98bn | $18,986.98bn |
| wic_total | dollars | $11.77bn | $11.90bn | $11.89bn | $11.89bn | $11.72bn | $11.73bn | $11.73bn | $11.72bn | $11.72bn | $11.77bn | $11.79bn | $11.79bn |
| tanf_total | dollars | $5.05bn | $5.19bn | $5.19bn | $5.19bn | $5.19bn | $5.19bn | $5.18bn | $5.24bn | $5.17bn | $5.18bn | $5.18bn | $5.18bn |
| refundable_ctc_total | dollars | $40.73bn | $40.91bn | $40.90bn | $40.88bn | $40.60bn | $40.62bn | $40.62bn | $40.61bn | $40.61bn | $40.62bn | $40.62bn | $40.62bn |
| employee_payroll_tax_total | dollars | $852.13bn | $839.75bn | $839.75bn | $839.75bn | $840.36bn | $840.36bn | $840.36bn | $840.36bn | $840.36bn | $840.52bn | $840.52bn | $840.52bn |
| premium_tax_credit_total | dollars | $46.44bn | $47.43bn | $47.52bn | $47.52bn | $47.66bn | $47.52bn | $47.51bn | $47.56bn | $47.56bn | $47.24bn | $47.24bn | $47.24bn |
| household_net_income_total | dollars | $17,426.40bn | $17,153.04bn | $17,150.91bn | $17,169.43bn | $17,169.36bn | $17,168.66bn | $17,163.59bn | $17,161.53bn | $17,198.26bn | $17,246.39bn | $17,245.94bn | $17,245.92bn |
| people_in_spm_poverty | people | 47.13m | 48.84m | 48.81m | 48.83m | 49.10m | 50.21m | 50.10m | 50.26m | 47.52m | 47.58m | 47.57m | 47.57m |

### Change from the previous point, 2026

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | −1.60% | +0.06% | +0.85% | +0.04% | −0.06% | +0.12% | +0.01% | +0.01% | −0.02% | +0.00% | +0.00% |
| ctc_total | dollars | +0.03% | 0 | −0.00% | +0.88% | +0.00% | −0.00% | −0.00% | −0.02% | 0 | 0 | 0 |
| eitc_total | dollars | +1.67% | −0.06% | −0.03% | +1.08% | +0.00% | −0.09% | −0.00% | −0.04% | +0.00% | −0.00% | 0 |
| social_security_total | dollars | −1.62% | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| snap_total | dollars | −0.17% | −0.25% | −2.78% | +0.15% | −2.92% | +0.28% | +0.12% | +0.33% | +0.04% | −0.27% | 0 |
| snap_units | SPM units | +1.22% | −0.20% | −1.55% | +0.01% | −0.38% | +2.72% | −0.00% | +0.01% | +0.01% | +0.02% | 0 |
| ssi_total | dollars | +0.56% | 0 | 0 | −2.00% | 0 | 0 | 0 | 0 | −0.59% | +0.02% | 0 |
| medicaid_enrollment | people | +1.37% | +0.15% | −0.03% | −0.02% | +0.33% | −0.50% | −1.00% | +0.81% | −0.11% | −0.78% | 0 |
| medicaid_total | dollars | +0.00% | +0.00% | −0.00% | +0.00% | −0.00% | +0.00% | −0.00% | +0.00% | −0.00% | +4.39% | 0 |
| state_income_tax_total | dollars | −2.36% | +0.04% | −3.27% | −0.57% | −0.04% | +0.12% | +0.18% | −0.13% | −0.13% | −0.03% | +0.00% |
| medicare_part_d_irmaa_total | dollars | +0.48% | 0 | +0.72% | +0.22% | 0 | +0.00% | 0 | 0 | 0 | 0 | 0 |
| medicare_cost_total | dollars | −0.01% | 0 | −0.02% | −0.01% | +38.33% | −0.00% | 0 | 0 | −1.89% | 0 | 0 |
| adjusted_gross_income_total | dollars | −1.22% | 0 | +0.35% | −0.15% | −0.01% | +0.13% | +0.00% | −0.00% | −0.00% | +0.01% | 0 |
| wic_total | dollars | +1.10% | −0.08% | −0.00% | −1.38% | +0.05% | +0.00% | −0.03% | 0 | +0.39% | +0.20% | 0 |
| tanf_total | dollars | +2.79% | 0 | 0 | 0 | 0 | −0.11% | +1.11% | −1.22% | +0.16% | 0 | 0 |
| refundable_ctc_total | dollars | +0.44% | −0.02% | −0.04% | −0.69% | +0.04% | −0.01% | −0.00% | +0.00% | +0.02% | +0.00% | −0.00% |
| employee_payroll_tax_total | dollars | −1.45% | 0 | 0 | +0.07% | 0 | 0 | 0 | 0 | +0.02% | 0 | 0 |
| premium_tax_credit_total | dollars | +2.13% | +0.19% | −0.01% | +0.30% | −0.29% | −0.02% | +0.11% | +0.00% | −0.68% | −0.01% | 0 |
| household_net_income_total | dollars | −1.57% | −0.01% | +0.11% | −0.00% | −0.00% | −0.03% | −0.01% | +0.21% | +0.28% | −0.00% | −0.00% |
| people_in_spm_poverty | people | +3.61% | −0.06% | +0.05% | +0.55% | +2.25% | −0.21% | +0.33% | −5.45% | +0.12% | −0.03% | 0 |

### Change from the previous point, in the row's unit, 2026

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | −$41.79bn | $1.62bn | $21.95bn | $1.04bn | −$1.56bn | $3.12bn | $0.22bn | $0.20bn | −$0.40bn | $0.12bn | $0.01bn |
| ctc_total | dollars | $0.05bn | 0 | −$0.01bn | $1.38bn | $0.00bn | −$0.00bn | −$0.00bn | −$0.03bn | 0 | 0 | 0 |
| eitc_total | dollars | $1.14bn | −$0.04bn | −$0.02bn | $0.75bn | $0.00bn | −$0.07bn | −$0.00bn | −$0.03bn | $0.00bn | −$0.00bn | 0 |
| social_security_total | dollars | −$27.67bn | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| snap_total | dollars | −$0.17bn | −$0.25bn | −$2.77bn | $0.14bn | −$2.84bn | $0.26bn | $0.11bn | $0.31bn | $0.04bn | −$0.26bn | 0 |
| snap_units | SPM units | 0.27m | −0.04m | −0.35m | 0.00m | −0.08m | 0.60m | −0.00m | 0.00m | 0.00m | 0.00m | 0 |
| ssi_total | dollars | $0.32bn | 0 | 0 | −$1.16bn | 0 | 0 | 0 | 0 | −$0.34bn | $0.01bn | 0 |
| medicaid_enrollment | people | 0.96m | 0.11m | −0.02m | −0.01m | 0.23m | −0.36m | −0.71m | 0.57m | −0.08m | −0.55m | 0 |
| medicaid_total | dollars | $0.00bn | $0.00bn | −$0.00bn | $0.00bn | −$0.00bn | $0.00bn | −$0.00bn | $0.00bn | −$0.00bn | $38.67bn | 0 |
| state_income_tax_total | dollars | −$14.50bn | $0.23bn | −$19.61bn | −$3.33bn | −$0.26bn | $0.71bn | $1.02bn | −$0.75bn | −$0.74bn | −$0.15bn | $0.00bn |
| medicare_part_d_irmaa_total | dollars | $0.02bn | 0 | $0.03bn | $0.01bn | 0 | $0.00bn | 0 | 0 | 0 | 0 | 0 |
| medicare_cost_total | dollars | −$0.10bn | 0 | −$0.15bn | −$0.05bn | $262.11bn | −$0.00bn | 0 | 0 | −$17.89bn | 0 | 0 |
| adjusted_gross_income_total | dollars | −$233.01bn | 0 | $65.39bn | −$27.59bn | −$1.63bn | $24.04bn | $0.21bn | −$0.04bn | −$0.01bn | $1.00bn | 0 |
| wic_total | dollars | $0.13bn | −$0.01bn | −$0.00bn | −$0.16bn | $0.01bn | $0.00bn | −$0.00bn | 0 | $0.05bn | $0.02bn | 0 |
| tanf_total | dollars | $0.14bn | 0 | 0 | 0 | 0 | −$0.01bn | $0.06bn | −$0.06bn | $0.01bn | 0 | 0 |
| refundable_ctc_total | dollars | $0.18bn | −$0.01bn | −$0.02bn | −$0.28bn | $0.02bn | −$0.00bn | −$0.00bn | $0.00bn | $0.01bn | $0.00bn | −$0.00bn |
| employee_payroll_tax_total | dollars | −$12.38bn | 0 | 0 | $0.61bn | 0 | 0 | 0 | 0 | $0.16bn | 0 | 0 |
| premium_tax_credit_total | dollars | $0.99bn | $0.09bn | −$0.01bn | $0.14bn | −$0.14bn | −$0.01bn | $0.05bn | $0.00bn | −$0.32bn | −$0.00bn | 0 |
| household_net_income_total | dollars | −$273.36bn | −$2.12bn | $18.52bn | −$0.07bn | −$0.70bn | −$5.07bn | −$2.07bn | $36.73bn | $48.14bn | −$0.46bn | −$0.02bn |
| people_in_spm_poverty | people | 1.70m | −0.03m | 0.02m | 0.27m | 1.11m | −0.11m | 0.16m | −2.74m | 0.06m | −0.01m | 0 |

### Change from point 1, 2026

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | −1.60% | −1.54% | −0.70% | −0.66% | −0.72% | −0.60% | −0.59% | −0.58% | −0.60% | −0.59% | −0.59% |
| ctc_total | dollars | +0.03% | +0.03% | +0.03% | +0.91% | +0.91% | +0.91% | +0.91% | +0.89% | +0.89% | +0.89% | +0.89% |
| eitc_total | dollars | +1.67% | +1.61% | +1.58% | +2.67% | +2.68% | +2.58% | +2.58% | +2.54% | +2.54% | +2.54% | +2.54% |
| social_security_total | dollars | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% | −1.62% |
| snap_total | dollars | −0.17% | −0.42% | −3.19% | −3.05% | −5.88% | −5.61% | −5.50% | −5.19% | −5.15% | −5.41% | −5.41% |
| snap_units | SPM units | +1.22% | +1.02% | −0.55% | −0.54% | −0.93% | +1.77% | +1.77% | +1.78% | +1.79% | +1.81% | +1.81% |
| ssi_total | dollars | +0.56% | +0.56% | +0.56% | −1.45% | −1.45% | −1.45% | −1.45% | −1.45% | −2.03% | −2.01% | −2.01% |
| medicaid_enrollment | people | +1.37% | +1.52% | +1.49% | +1.47% | +1.80% | +1.29% | +0.28% | +1.09% | +0.98% | +0.19% | +0.19% |
| medicaid_total | dollars | +0.00% | +0.00% | +0.00% | +0.00% | +0.00% | +0.00% | +0.00% | +0.00% | +0.00% | +4.39% | +4.39% |
| state_income_tax_total | dollars | −2.36% | −2.32% | −5.52% | −6.06% | −6.10% | −5.99% | −5.82% | −5.94% | −6.06% | −6.09% | −6.09% |
| medicare_part_d_irmaa_total | dollars | +0.48% | +0.48% | +1.21% | +1.43% | +1.43% | +1.43% | +1.43% | +1.43% | +1.43% | +1.43% | +1.43% |
| medicare_cost_total | dollars | −0.01% | −0.01% | −0.04% | −0.04% | +38.27% | +38.27% | +38.27% | +38.27% | +35.65% | +35.65% | +35.65% |
| adjusted_gross_income_total | dollars | −1.22% | −1.22% | −0.87% | −1.02% | −1.03% | −0.90% | −0.90% | −0.90% | −0.90% | −0.90% | −0.90% |
| wic_total | dollars | +1.10% | +1.02% | +1.02% | −0.38% | −0.33% | −0.33% | −0.36% | −0.36% | +0.02% | +0.22% | +0.22% |
| tanf_total | dollars | +2.79% | +2.79% | +2.79% | +2.79% | +2.79% | +2.68% | +3.82% | +2.55% | +2.71% | +2.71% | +2.71% |
| refundable_ctc_total | dollars | +0.44% | +0.42% | +0.38% | −0.31% | −0.27% | −0.28% | −0.28% | −0.28% | −0.26% | −0.26% | −0.26% |
| employee_payroll_tax_total | dollars | −1.45% | −1.45% | −1.45% | −1.38% | −1.38% | −1.38% | −1.38% | −1.38% | −1.36% | −1.36% | −1.36% |
| premium_tax_credit_total | dollars | +2.13% | +2.33% | +2.32% | +2.62% | +2.32% | +2.30% | +2.41% | +2.41% | +1.72% | +1.71% | +1.71% |
| household_net_income_total | dollars | −1.57% | −1.58% | −1.47% | −1.47% | −1.48% | −1.51% | −1.52% | −1.31% | −1.03% | −1.04% | −1.04% |
| people_in_spm_poverty | people | +3.61% | +3.55% | +3.60% | +4.17% | +6.52% | +6.29% | +6.64% | +0.83% | +0.96% | +0.93% | +0.93% |

### Change from point 1, in the row's unit, 2026

| Row | Unit | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| income_tax_net | dollars | −$41.79bn | −$40.17bn | −$18.22bn | −$17.18bn | −$18.74bn | −$15.62bn | −$15.39bn | −$15.20bn | −$15.60bn | −$15.48bn | −$15.47bn |
| ctc_total | dollars | $0.05bn | $0.05bn | $0.05bn | $1.43bn | $1.43bn | $1.43bn | $1.43bn | $1.40bn | $1.40bn | $1.40bn | $1.40bn |
| eitc_total | dollars | $1.14bn | $1.10bn | $1.08bn | $1.83bn | $1.83bn | $1.76bn | $1.76bn | $1.73bn | $1.73bn | $1.73bn | $1.73bn |
| social_security_total | dollars | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn | −$27.67bn |
| snap_total | dollars | −$0.17bn | −$0.43bn | −$3.20bn | −$3.05bn | −$5.89bn | −$5.63bn | −$5.52bn | −$5.21bn | −$5.17bn | −$5.42bn | −$5.42bn |
| snap_units | SPM units | 0.27m | 0.23m | −0.12m | −0.12m | −0.21m | 0.39m | 0.39m | 0.40m | 0.40m | 0.40m | 0.40m |
| ssi_total | dollars | $0.32bn | $0.32bn | $0.32bn | −$0.84bn | −$0.84bn | −$0.84bn | −$0.84bn | −$0.84bn | −$1.18bn | −$1.16bn | −$1.16bn |
| medicaid_enrollment | people | 0.96m | 1.07m | 1.04m | 1.03m | 1.26m | 0.91m | 0.20m | 0.76m | 0.69m | 0.13m | 0.13m |
| medicaid_total | dollars | $0.00bn | $0.00bn | $0.00bn | $0.00bn | $0.00bn | $0.00bn | $0.00bn | $0.00bn | $0.00bn | $38.67bn | $38.67bn |
| state_income_tax_total | dollars | −$14.50bn | −$14.27bn | −$33.87bn | −$37.20bn | −$37.46bn | −$36.75bn | −$35.73bn | −$36.48bn | −$37.22bn | −$37.36bn | −$37.36bn |
| medicare_part_d_irmaa_total | dollars | $0.02bn | $0.02bn | $0.05bn | $0.06bn | $0.06bn | $0.06bn | $0.06bn | $0.06bn | $0.06bn | $0.06bn | $0.06bn |
| medicare_cost_total | dollars | −$0.10bn | −$0.10bn | −$0.25bn | −$0.30bn | $261.81bn | $261.81bn | $261.81bn | $261.81bn | $243.92bn | $243.92bn | $243.92bn |
| adjusted_gross_income_total | dollars | −$233.01bn | −$233.01bn | −$167.62bn | −$195.21bn | −$196.83bn | −$172.80bn | −$172.58bn | −$172.62bn | −$172.63bn | −$171.63bn | −$171.63bn |
| wic_total | dollars | $0.13bn | $0.12bn | $0.12bn | −$0.04bn | −$0.04bn | −$0.04bn | −$0.04bn | −$0.04bn | $0.00bn | $0.03bn | $0.03bn |
| tanf_total | dollars | $0.14bn | $0.14bn | $0.14bn | $0.14bn | $0.14bn | $0.14bn | $0.19bn | $0.13bn | $0.14bn | $0.14bn | $0.14bn |
| refundable_ctc_total | dollars | $0.18bn | $0.17bn | $0.16bn | −$0.13bn | −$0.11bn | −$0.11bn | −$0.11bn | −$0.11bn | −$0.11bn | −$0.11bn | −$0.11bn |
| employee_payroll_tax_total | dollars | −$12.38bn | −$12.38bn | −$12.38bn | −$11.77bn | −$11.77bn | −$11.77bn | −$11.77bn | −$11.77bn | −$11.61bn | −$11.61bn | −$11.61bn |
| premium_tax_credit_total | dollars | $0.99bn | $1.08bn | $1.08bn | $1.22bn | $1.08bn | $1.07bn | $1.12bn | $1.12bn | $0.80bn | $0.79bn | $0.79bn |
| household_net_income_total | dollars | −$273.36bn | −$275.48bn | −$256.97bn | −$257.03bn | −$257.73bn | −$262.80bn | −$264.87bn | −$228.14bn | −$180.00bn | −$180.46bn | −$180.48bn |
| people_in_spm_poverty | people | 1.70m | 1.67m | 1.70m | 1.97m | 3.07m | 2.97m | 3.13m | 0.39m | 0.45m | 0.44m | 0.44m |


# Defect replay

This replay runs Microcosm's stored-input register (`packages/microcosm-data/src/microcosm/data/stored_inputs.py` at `85d513bb5`, file sha256 `76590c408c89…`, register sha256 `f211da96d7be…`) on the real bytes. Every cell comes from the part files beside this one.

## WIC pair (national default, policyengine-us 2.2.1)

| Check | Result |
|---|---|
| What the name rule says | Refuses the national file for `medicare_part_b_premiums`, `would_claim_wic` |
| What the reverse source-input check says | Passes: `is_spm_independent_minor_role` stored |
| What the value checks show | 0 missing of 166,321 stored draws; WIC as loaded $11.52bn, with the stored draw $6.63bn |
| Whether the real code raises | No: 2.2.1 loads the file and defines no `would_claim_wic`, so the stored draw goes unread (take-up input as loaded 100.00% of people, weighted) |
| Caught by the name rule, or missed, and what catches it | The name rule catches it: it refuses `would_claim_wic` under 2.2.1. |

## Regional file (a): missing WIC decisions

| Check | Result |
|---|---|
| What the name rule says | Refuses the regional file for `medicare_part_b_premiums`, `would_claim_wic`. Under the live name it passes the same column |
| What the reverse source-input check says | Fails: missing `is_spm_independent_minor_role` (it checks source inputs, not WIC) |
| What the value checks show | 3,422,888 missing of 3,589,209 stored values, 3,422,888 on `acs_2024_1yr` people and 0 elsewhere; national: 0 missing |
| Whether the real code raises | py-6.2.3: raises `ValueError`: "Cannot map stored 'would_claim_wic' onto 'takes_up_wic_if_eligible' for 2024: the stored column has missing values."; py-6.2.5: passes, filling 3,422,888 missing cells. National control: py-6.2.3: passes; py-6.2.5: passes |
| Caught by the name rule, or missed, and what catches it | The name rule flags the column only by its retired name: stored as `takes_up_wic_if_eligible`, the same column passes it. A null count catches it: 3,422,888 stored values are missing. |

## Regional file (b): SPM units with no classified adult

| Check | Result |
|---|---|
| What the name rule says | Says nothing about the role: it refuses `medicare_part_b_premiums`, `would_claim_wic` |
| What the reverse source-input check says | Fails: missing `is_spm_independent_minor_role` |
| What the value checks show | 5,274 SPM units have no classified adult: 1,946 with no member aged 15 or over, 3,328 with a member aged 15 to 17, 0 with no recorded age (national: 0) |
| Whether the real code raises | Failing subset (200 households): raises `SPMInputError` `SPM_COMPOSITION_REQUIRED`: "SPM unit has no classified adult: supply source-backed independence or household head/spouse structure". Control subset (200 households): computes 200 units. National whole file: computes 59,900 units |
| Caught by the name rule, or missed, and what catches it | The name rule misses it. The reverse source-input check catches the missing column (`is_spm_independent_minor_role`). The composition count shows what the role cannot fix: of 5,274 units with no classified adult, 1,946 have no member aged 15 or over, so supplying the role alone cannot clear those. |

## Claims checked

| Claim | Expected | Measured | Holds |
|---|---|---|---|
| The name rule refuses the national file for exactly `medicare_part_b_premiums`, `would_claim_wic` under 2.2.1 | ["medicare_part_b_premiums", "would_claim_wic"] | ["medicare_part_b_premiums", "would_claim_wic"] | yes |
| The name rule refuses the regional file for exactly `medicare_part_b_premiums`, `would_claim_wic` under 2.2.1 | ["medicare_part_b_premiums", "would_claim_wic"] | ["medicare_part_b_premiums", "would_claim_wic"] | yes |
| National file: SPM units with no classified adult | 0 | 0 | yes |
| Regional file: SPM units with no classified adult | 5274 | 5274 | yes |
| Regional units with no classified adult whose oldest member is under 15 | 1946 | 1946 | yes |
| policyengine 6.2.3 raises the quoted ValueError on the regional file | "Cannot map stored 'would_claim_wic' onto 'takes_up_wic_if_eligible' for 2024: the stored column has missing values." | "Cannot map stored 'would_claim_wic' onto 'takes_up_wic_if_eligible' for 2024: the stored column has missing values." | yes |
| policyengine 6.2.5 maps the regional file's WIC column | "passes" | "passes" | yes |
| The national file maps under 6.2.3 and 6.2.5 | "passes" | "passes" | yes |
| 2.2.1 refuses spm_unit_spm_threshold for 2026 with SPM_COMPOSITION_REQUIRED on the failing subset | "SPM_COMPOSITION_REQUIRED" | "SPM_COMPOSITION_REQUIRED" | yes |
| The control subset computes the threshold | "computes" | "computes" | yes |

## Storage format

| File | person | household | tax_unit | spm_unit | family | marital_unit |
|---|---|---|---|---|---|---|
| national | table | table | table | table | table | table |
| regional | fixed | fixed | fixed | fixed | fixed | fixed |

## Runner

| Job | Environment | Part | Peak RSS (MB) | Wall time | Exit |
|---|---|---|---|---|---|
| national | engine-shipped | register | 765 | 0:28.12 | 0 |
| national | engine-shipped | spm_composition | 150 | 0:01.87 | 0 |
| national | engine-shipped | spm_refusal | 3,349 | 2:24.62 | 0 |
| national | py-6.2.3 | wic_mapping | 986 | 0:24.35 | 0 |
| national | py-6.2.5 | wic_mapping | 986 | 0:24.45 | 0 |
| national | engine-shipped | wic_nulls | 215 | 0:07.52 | 0 |
| national | engine-shipped | wic_pair | 15,221 | 15:15.04 | 0 |
| regional | engine-shipped | register | 742 | 0:30.08 | 0 |
| regional | engine-shipped | spm_composition | 744 | 0:13.49 | 0 |
| regional | engine-shipped | spm_refusal | 1,597 | 0:47.15 | 0 |
| regional | py-6.2.3 | wic_mapping | 1,736 | 0:34.68 | 0 |
| regional | py-6.2.5 | wic_mapping | 1,736 | 0:37.68 | 0 |
| regional | engine-shipped | wic_nulls | 1,242 | 0:16.46 | 0 |

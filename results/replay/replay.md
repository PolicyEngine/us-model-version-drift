# Defect replay

This replay runs Microcosm's stored-input register (`packages/microcosm-data/src/microcosm/data/stored_inputs.py` at `85d513bb5`, file sha256 `76590c408c89…`, register sha256 `f211da96d7be…`) on the real bytes. Its measured results come from the part files beside this one, its expected values from `scripts/replay.py`, and its runner table from the timing logs in `logs/`.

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
| policyengine 6.2.3 raises the quoted ValueError on the regional file | {"type": "ValueError", "message": "Cannot map stored 'would_claim_wic' onto 'takes_up_wic_if_eligible' for 2024: the stored column has missing values."} | {"type": "ValueError", "message": "Cannot map stored 'would_claim_wic' onto 'takes_up_wic_if_eligible' for 2024: the stored column has missing values."} | yes |
| policyengine 6.2.5 maps the regional file's WIC column | "applies the mapping, fills every counted missing cell and keeps each stored draw on its own person" | {"mapped": true, "filled": 3422888, "missing": 3422888, "inputs_agree": true} | yes |
| The national file maps under 6.2.3 and 6.2.5 | "applies the mapping in both environments and keeps each stored draw on its own person" | {"py-6.2.3": true, "py-6.2.5": true} | yes |
| 2.2.1 refuses spm_unit_spm_threshold for 2026 with SPM_COMPOSITION_REQUIRED on the failing subset | "SPM_COMPOSITION_REQUIRED" | "SPM_COMPOSITION_REQUIRED" | yes |
| The control subset computes the threshold | "one finite threshold for every control unit" | {"control_units": 200, "finite": 200} | yes |

## Storage format

| File | person | household | tax_unit | spm_unit | family | marital_unit |
|---|---|---|---|---|---|---|
| national | table | table | table | table | table | table |
| regional | fixed | fixed | fixed | fixed | fixed | fixed |

## Runner

| Job | Environment | Part | Peak RSS (MiB) | Wall time | Exit |
|---|---|---|---|---|---|
| national | engine-shipped | register | 765 | 0:28.72 | 0 |
| national | engine-shipped | spm_composition | 152 | 0:02.01 | 0 |
| national | engine-shipped | spm_refusal | 3,356 | 2:23.44 | 0 |
| national | py-6.2.3 | wic_mapping | 988 | 0:24.40 | 0 |
| national | py-6.2.5 | wic_mapping | 988 | 0:24.31 | 0 |
| national | engine-shipped | wic_nulls | 218 | 0:07.72 | 0 |
| national | engine-shipped | wic_pair | 15,226 | 15:49.75 | 0 |
| regional | engine-shipped | register | 743 | 0:30.56 | 0 |
| regional | engine-shipped | spm_composition | 769 | 0:14.41 | 0 |
| regional | engine-shipped | spm_refusal | 1,626 | 0:45.02 | 0 |
| regional | py-6.2.3 | wic_mapping | 1,738 | 0:35.08 | 0 |
| regional | py-6.2.5 | wic_mapping | 1,738 | 0:38.36 | 0 |
| regional | engine-shipped | wic_nulls | 1,238 | 0:13.07 | 0 |

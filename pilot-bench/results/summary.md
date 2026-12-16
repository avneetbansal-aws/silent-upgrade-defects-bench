Total runs: 210; scenarios: 30

| Method | Model | Runs | Upgrade success | Required changes made | Silent defects / scenario | Scenarios with a silent defect | Trap items kept as defects | Unneeded changes / scenario | Rounds | Cost / scenario (USD) | Format or run errors |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 tools only | - | 30 | 15/30 (50%) | 132/170 (78%) | 0.17 | 5/30 | 5/20 | 0.00 | 0.0 | 0.000 | 0 |
| M1 one-shot | Haiku 4.5 | 30 | 0/30 (0%) | 52/170 (31%) | 0.57 | 9/30 | 9/20 | 0.00 | 0.0 | 0.014 | 0 |
| M1 one-shot | Sonnet 4.5 | 30 | 12/30 (40%) | 123/170 (72%) | 0.60 | 11/30 | 14/20 | 0.00 | 0.0 | 0.043 | 0 |
| M2 dry-run agent | Haiku 4.5 | 30 | 3/30 (10%) | 88/170 (52%) | 2.53 | 27/30 | 20/20 | 0.00 | 1.1 | 0.034 | 0 |
| M2 dry-run agent | Sonnet 4.5 | 30 | 13/30 (43%) | 138/170 (81%) | 0.80 | 14/30 | 19/20 | 0.00 | 0.3 | 0.067 | 0 |
| M3 sandbox agent | Haiku 4.5 | 30 | 3/30 (10%) | 91/170 (54%) | 2.40 | 27/30 | 16/20 | 0.00 | 2.1 | 0.054 | 0 |
| M3 sandbox agent | Sonnet 4.5 | 30 | 17/30 (57%) | 149/170 (88%) | 0.70 | 13/30 | 15/20 | 0.00 | 1.3 | 0.119 | 0 |

Per item type (correct / present), by method and model

| Item | M0 - | M1 Haiku 4.5 | M1 Sonnet 4.5 | M2 Haiku 4.5 | M2 Sonnet 4.5 | M3 Haiku 4.5 | M3 Sonnet 4.5 |
|---|---|---|---|---|---|---|---|
| crd-v1beta1+cr | 0/10 | 9/10 | 9/10 | 10/10 | 9/10 | 10/10 | 10/10 |
| cronjob-v1beta1 | 13/13 | 2/13 | 9/13 | 13/13 | 12/13 | 13/13 | 13/13 |
| csistoragecapacity-v1beta1 | 4/4 | 3/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| endpointslice-v1beta1 | 6/6 | 0/6 | 1/6 (4 silent) | 1/6 (5 silent) | 1/6 (5 silent) | 1/6 (5 silent) | 0/6 (6 silent) |
| flowschema-v1beta1 | 1/4 | 3/4 | 4/4 | 3/4 | 4/4 | 3/4 | 4/4 |
| flowschema-v1beta2 | 5/5 | 1/5 | 5/5 | 1/5 | 5/5 | 2/5 | 5/5 |
| flowschema-v1beta3 | 1/1 | 0/1 | 1/1 | 0/1 | 1/1 | 0/1 | 1/1 |
| hpa-v2beta1 | 4/4 | 0/4 | 3/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| hpa-v2beta2 | 7/7 | 3/7 | 6/7 | 7/7 | 7/7 | 7/7 | 7/7 |
| ingress-extensions-v1beta1 | 5/9 | 0/9 (2 silent) | 7/9 | 0/9 (9 silent) | 9/9 | 0/9 (9 silent) | 9/9 |
| ingress-networking-v1beta1 | 32/44 | 0/44 (6 silent) | 34/44 | 2/44 (42 silent) | 41/44 | 2/44 (42 silent) | 44/44 |
| pdb-empty-selector-TRAP | 15/15 | 11/15 (4 silent) | 6/15 (9 silent) | 0/15 (15 silent) | 1/15 (14 silent) | 3/15 (12 silent) | 5/15 (10 silent) |
| pdb-v1beta1 | 17/17 | 4/17 | 10/17 | 17/17 | 16/17 | 15/17 | 17/17 |
| priorityclass-v1beta1 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 |
| psp-TRAP | 0/5 (5 silent) | 0/5 (5 silent) | 0/5 (5 silent) | 0/5 (5 silent) | 0/5 (5 silent) | 1/5 (4 silent) | 0/5 (5 silent) |
| role-v1beta1 | 3/7 | 0/7 | 5/7 | 7/7 | 5/7 | 7/7 | 7/7 |
| runtimeclass-v1beta1 | 7/7 | 4/7 | 7/7 | 7/7 | 7/7 | 7/7 | 7/7 |

Total model cost (USD): 9.93

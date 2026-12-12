| site      | parc_id   |   v1 |   nested | nested_config                                         |   best_single_in_sample |
|:----------|:----------|-----:|---------:|:------------------------------------------------------|------------------------:|
| rovinari  | GJ-003    |   84 |     96.9 | leaf 1, no_fwd_no_vs2023, adv 0.50, sharp 1.5, minb 7 |                    96.9 |
| vacaresti | DB-002    |   77 |     91.4 | leaf 8, no_fwd, adv 0.50, sharp 1.5, minb 4           |                    94.3 |
| stalpu_2  | BZ-002    |   71 |     91.4 | leaf 1, no_fwd, adv 0.50, sharp 1.5, minb 7           |                    94.3 |
| isalnita  | DJ-001    |   85 |     91.2 | leaf 1, no_fwd_no_vs2023, adv 0.20, sharp 0.5, minb 7 |                    97.1 |
| tismana_2 | GJ-002    |   97 |     90.6 | leaf 1, no_fwd, adv 0.50, sharp 1.0, minb 7           |                    90.6 |
| tismana_1 | GJ-001    |   59 |     90.6 | leaf 1, no_fwd, adv 0.50, sharp 1.0, minb 4           |                    90.6 |
| giurgiu   | GR-003    |   71 |     85.3 | leaf 3, no_fwd_no_vs2023, adv 0.50, sharp 1.0, minb 4 |                    85.3 |
| teius     | AB-001    |   91 |     67.6 | leaf 1, no_fwd, adv 0.35, sharp 1.0, minb 7           |                    82.4 |
| titu      | DB-001    |   88 |     29.4 | leaf 1, no_fwd, adv 0.70, sharp 1.0, minb 4           |                    73.5 |

Mean over 9 parks: v1 80.3% | nested LOPO 81.6% | best single config in-sample 89.4% (1, 'no_fwd_no_vs2023', 0.5, 1.0, 4)

Top configs (LOPO model, config picked on all 9 = in-sample):
- (1, 'no_fwd_no_vs2023', 0.5, 1.0, 4): 89.4% {'giurgiu': 85, 'isalnita': 97, 'rovinari': 97, 'stalpu_2': 94, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (3, 'no_fwd', 0.5, 1.0, 4): 89.4% {'giurgiu': 79, 'isalnita': 100, 'rovinari': 94, 'stalpu_2': 100, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (1, 'no_fwd', 0.5, 1.0, 4): 89.1% {'giurgiu': 85, 'isalnita': 100, 'rovinari': 91, 'stalpu_2': 94, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (1, 'no_fwd', 0.7, 1.5, 4): 89.1% {'giurgiu': 79, 'isalnita': 100, 'rovinari': 91, 'stalpu_2': 100, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (3, 'no_fwd', 0.5, 1.0, 1): 88.8% {'giurgiu': 76, 'isalnita': 100, 'rovinari': 94, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (8, 'no_fwd', 0.5, 1.0, 4): 88.8% {'giurgiu': 79, 'isalnita': 97, 'rovinari': 94, 'stalpu_2': 100, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 91}
- (1, 'no_fwd_no_vs2023', 0.5, 1.0, 1): 88.5% {'giurgiu': 76, 'isalnita': 97, 'rovinari': 97, 'stalpu_2': 94, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (8, 'no_fwd', 0.5, 1.0, 1): 88.4% {'giurgiu': 76, 'isalnita': 97, 'rovinari': 94, 'stalpu_2': 97, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 91}

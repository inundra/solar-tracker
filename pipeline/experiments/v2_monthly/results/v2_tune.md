| site      | parc_id   |   v1 |   nested | nested_config                       |   best_single_in_sample |
|:----------|:----------|-----:|---------:|:------------------------------------|------------------------:|
| stalpu_2  | BZ-002    |   71 |     97.1 | leaf 1, no_fwd, adv 0.35, sharp 0.5 |                    97.1 |
| vacaresti | DB-002    |   77 |     94.3 | leaf 1, no_fwd, adv 0.35, sharp 0.5 |                    94.3 |
| isalnita  | DJ-001    |   85 |     94.1 | leaf 3, no_fwd, adv 0.35, sharp 1.0 |                    94.1 |
| tismana_2 | GJ-002    |   97 |     90.6 | leaf 1, no_fwd, adv 0.35, sharp 1.0 |                    90.6 |
| rovinari  | GJ-003    |   84 |     90.6 | leaf 1, no_fwd, adv 0.35, sharp 1.0 |                    93.8 |
| tismana_1 | GJ-001    |   59 |     90.6 | leaf 1, no_fwd, adv 0.35, sharp 1.0 |                    90.6 |
| teius     | AB-001    |   91 |     79.4 | leaf 1, no_fwd, adv 0.35, sharp 1.0 |                    82.4 |
| giurgiu   | GR-003    |   71 |     76.5 | leaf 8, no_fwd, adv 0.20, sharp 0.5 |                    76.5 |
| titu      | DB-001    |   88 |     44.1 | leaf 3, no_fwd, adv 0.20, sharp 0.5 |                    76.5 |

Mean over 9 parks: v1 80.3% | nested LOPO 84.2% | best single config in-sample 88.4% (leaf 3, no_fwd, adv 0.35, sharp 1.0)

Top configs (LOPO model, config picked on all 9 = in-sample):
- (3, 'no_fwd', 0.35, 1.0): 88.4% {'giurgiu': 76, 'isalnita': 94, 'rovinari': 94, 'stalpu_2': 97, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (8, 'no_fwd', 0.35, 1.0): 87.8% {'giurgiu': 76, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 97, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 91}
- (3, 'no_fwd', 0.2, 0.5): 84.5% {'giurgiu': 76, 'isalnita': 94, 'rovinari': 94, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 94}
- (8, 'no_fwd', 0.2, 0.5): 84.2% {'giurgiu': 76, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 97, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 91}
- (1, 'no_fwd', 0.2, 0.5): 83.8% {'giurgiu': 76, 'isalnita': 94, 'rovinari': 91, 'stalpu_2': 94, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 94}
- (1, 'no_fwd', 0.35, 1.0): 83.8% {'giurgiu': 76, 'isalnita': 94, 'rovinari': 91, 'stalpu_2': 94, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 94}
- (1, 'all', 0.2, 0.5): 83.6% {'giurgiu': 65, 'isalnita': 91, 'rovinari': 97, 'stalpu_2': 94, 'teius': 71, 'tismana_1': 91, 'tismana_2': 94, 'titu': 68, 'vacaresti': 83}
- (1, 'all', 0.35, 1.0): 83.6% {'giurgiu': 65, 'isalnita': 91, 'rovinari': 97, 'stalpu_2': 94, 'teius': 71, 'tismana_1': 91, 'tismana_2': 94, 'titu': 68, 'vacaresti': 83}

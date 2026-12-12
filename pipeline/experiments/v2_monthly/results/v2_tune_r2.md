| site      | parc_id   |   v1 |   nested | nested_config                                 |   best_single_in_sample |
|:----------|:----------|-----:|---------:|:----------------------------------------------|------------------------:|
| stalpu_2  | BZ-002    |   71 |     97.1 | leaf 3, no_fwd, adv 0.50, sharp 1.0           |                    97.1 |
| rovinari  | GJ-003    |   84 |     93.8 | leaf 3, no_fwd_no_ring, adv 0.20, sharp 1.5   |                    93.8 |
| vacaresti | DB-002    |   77 |     91.4 | leaf 8, no_fwd, adv 0.50, sharp 1.5           |                    94.3 |
| isalnita  | DJ-001    |   85 |     91.2 | leaf 1, no_fwd_no_ring, adv 0.20, sharp 1.0   |                   100   |
| tismana_2 | GJ-002    |   97 |     90.6 | leaf 1, no_fwd, adv 0.50, sharp 1.0           |                    90.6 |
| tismana_1 | GJ-001    |   59 |     90.6 | leaf 1, no_fwd, adv 0.50, sharp 1.0           |                    90.6 |
| teius     | AB-001    |   91 |     79.4 | leaf 1, no_fwd, adv 0.35, sharp 1.0           |                    79.4 |
| giurgiu   | GR-003    |   71 |     76.5 | leaf 3, no_fwd_no_vs2023, adv 0.50, sharp 1.0 |                    76.5 |
| titu      | DB-001    |   88 |     76.5 | leaf 1, no_fwd, adv 0.50, sharp 1.0           |                    76.5 |

Mean over 9 parks: v1 80.3% | nested LOPO 87.5% | best single config in-sample 88.8% (leaf 3, no_fwd, adv 0.5, sharp 1.0)

Top configs (LOPO model, config picked on all 9 = in-sample):
- (3, 'no_fwd', 0.5, 1.0): 88.8% {'giurgiu': 76, 'isalnita': 100, 'rovinari': 94, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (1, 'no_fwd_no_vs2023', 0.5, 1.0): 88.5% {'giurgiu': 76, 'isalnita': 97, 'rovinari': 97, 'stalpu_2': 94, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (8, 'no_fwd', 0.5, 1.0): 88.4% {'giurgiu': 76, 'isalnita': 97, 'rovinari': 94, 'stalpu_2': 97, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 91}
- (3, 'no_fwd', 0.35, 1.0): 88.4% {'giurgiu': 76, 'isalnita': 94, 'rovinari': 94, 'stalpu_2': 97, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (1, 'no_fwd', 0.5, 1.0): 88.4% {'giurgiu': 76, 'isalnita': 100, 'rovinari': 91, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (1, 'no_fwd', 0.7, 1.5): 88.4% {'giurgiu': 76, 'isalnita': 100, 'rovinari': 91, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (3, 'no_fwd', 0.5, 1.5): 88.1% {'giurgiu': 76, 'isalnita': 94, 'rovinari': 94, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (1, 'no_fwd_no_vs2023', 0.35, 1.0): 87.8% {'giurgiu': 76, 'isalnita': 91, 'rovinari': 97, 'stalpu_2': 94, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}

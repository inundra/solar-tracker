| site      | parc_id   |   v1 |   nested | chosen (adv, minb)   |   best_fixed_in_sample |
|:----------|:----------|-----:|---------:|:---------------------|-----------------------:|
| stalpu_2  | BZ-002    |   71 |    100   | (0.5, 4)             |                  100   |
| vacaresti | DB-002    |   77 |     94.3 | (0.35, 1)            |                   94.3 |
| rovinari  | GJ-003    |   84 |     93.8 | (0.35, 4)            |                   93.8 |
| isalnita  | DJ-001    |   85 |     91.2 | (0.35, 7)            |                   97.1 |
| tismana_2 | GJ-002    |   97 |     90.6 | (0.35, 7)            |                   90.6 |
| tismana_1 | GJ-001    |   59 |     90.6 | (0.5, 7)             |                   90.6 |
| teius     | AB-001    |   91 |     82.4 | (0.35, 4)            |                   82.4 |
| giurgiu   | GR-003    |   71 |     76.5 | (0.5, 1)             |                   79.4 |
| titu      | DB-001    |   88 |     73.5 | (0.5, 4)             |                   73.5 |

Mean: v1 80.3% | nested 88.1% | best fixed decoder in-sample 89.1% (0.5, 4)

All decoder settings (in-sample means):
- (0.2, 1): 82.6% {'giurgiu': 76, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 94, 'teius': 68, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 94}
- (0.2, 4): 83.5% {'giurgiu': 85, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 94, 'teius': 68, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 94}
- (0.2, 7): 81.9% {'giurgiu': 74, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 91, 'teius': 68, 'tismana_1': 91, 'tismana_2': 91, 'titu': 44, 'vacaresti': 94}
- (0.35, 1): 87.8% {'giurgiu': 76, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 76, 'vacaresti': 94}
- (0.35, 4): 88.4% {'giurgiu': 85, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 94, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (0.35, 7): 88.1% {'giurgiu': 94, 'isalnita': 91, 'rovinari': 94, 'stalpu_2': 91, 'teius': 74, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (0.5, 1): 83.5% {'giurgiu': 76, 'isalnita': 97, 'rovinari': 94, 'stalpu_2': 97, 'teius': 79, 'tismana_1': 91, 'tismana_2': 91, 'titu': 32, 'vacaresti': 94}
- (0.5, 4): 89.1% {'giurgiu': 79, 'isalnita': 97, 'rovinari': 94, 'stalpu_2': 100, 'teius': 82, 'tismana_1': 91, 'tismana_2': 91, 'titu': 74, 'vacaresti': 94}
- (0.5, 7): 86.8% {'giurgiu': 82, 'isalnita': 97, 'rovinari': 94, 'stalpu_2': 91, 'teius': 74, 'tismana_1': 91, 'tismana_2': 91, 'titu': 68, 'vacaresti': 94}

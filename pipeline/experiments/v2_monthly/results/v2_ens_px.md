| site      | parc_id   |   v1 |   nested | chosen (adv, minb)   |   best_fixed_in_sample |
|:----------|:----------|-----:|---------:|:---------------------|-----------------------:|
| stalpu_2  | BZ-002    |   71 |     94.3 | (0.5, 4)             |                   94.3 |
| vacaresti | DB-002    |   77 |     94.3 | (0.5, 4)             |                   94.3 |
| rovinari  | GJ-003    |   84 |     93.8 | (0.5, 4)             |                   93.8 |
| tismana_1 | GJ-001    |   59 |     90.6 | (0.35, 4)            |                   90.6 |
| giurgiu   | GR-003    |   71 |     85.3 | (0.2, 4)             |                   79.4 |
| teius     | AB-001    |   91 |     79.4 | (0.35, 7)            |                   88.2 |
| tismana_2 | GJ-002    |   97 |     78.1 | (0.35, 7)            |                   78.1 |
| isalnita  | DJ-001    |   85 |     70.6 | (0.5, 4)             |                   70.6 |
| titu      | DB-001    |   88 |     29.4 | (0.5, 7)             |                   29.4 |

Mean: v1 80.3% | nested 79.5% | best fixed decoder in-sample 79.9% (0.5, 4)

All decoder settings (in-sample means):
- (0.2, 1): 77.3% {'giurgiu': 76, 'isalnita': 65, 'rovinari': 94, 'stalpu_2': 91, 'teius': 74, 'tismana_1': 91, 'tismana_2': 78, 'titu': 32, 'vacaresti': 94}
- (0.2, 4): 79.2% {'giurgiu': 85, 'isalnita': 65, 'rovinari': 94, 'stalpu_2': 94, 'teius': 74, 'tismana_1': 91, 'tismana_2': 78, 'titu': 38, 'vacaresti': 94}
- (0.2, 7): 78.6% {'giurgiu': 74, 'isalnita': 65, 'rovinari': 94, 'stalpu_2': 91, 'teius': 74, 'tismana_1': 91, 'tismana_2': 78, 'titu': 47, 'vacaresti': 94}
- (0.35, 1): 77.6% {'giurgiu': 76, 'isalnita': 65, 'rovinari': 94, 'stalpu_2': 91, 'teius': 79, 'tismana_1': 91, 'tismana_2': 78, 'titu': 29, 'vacaresti': 94}
- (0.35, 4): 78.9% {'giurgiu': 85, 'isalnita': 65, 'rovinari': 94, 'stalpu_2': 94, 'teius': 79, 'tismana_1': 91, 'tismana_2': 78, 'titu': 29, 'vacaresti': 94}
- (0.35, 7): 79.5% {'giurgiu': 94, 'isalnita': 65, 'rovinari': 94, 'stalpu_2': 91, 'teius': 79, 'tismana_1': 91, 'tismana_2': 78, 'titu': 29, 'vacaresti': 94}
- (0.5, 1): 79.2% {'giurgiu': 76, 'isalnita': 71, 'rovinari': 94, 'stalpu_2': 94, 'teius': 85, 'tismana_1': 91, 'tismana_2': 78, 'titu': 29, 'vacaresti': 94}
- (0.5, 4): 79.9% {'giurgiu': 79, 'isalnita': 71, 'rovinari': 94, 'stalpu_2': 94, 'teius': 88, 'tismana_1': 91, 'tismana_2': 78, 'titu': 29, 'vacaresti': 94}
- (0.5, 7): 79.5% {'giurgiu': 88, 'isalnita': 71, 'rovinari': 94, 'stalpu_2': 91, 'teius': 79, 'tismana_1': 91, 'tismana_2': 78, 'titu': 29, 'vacaresti': 94}

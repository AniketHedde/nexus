# Surrogate model results

Trained on 200 networks, 160 failure cases each, 40 epochs. Tested on every failure pair of unseen networks.

- Spearman: how well the ranking of pairs matches (1 is perfect).
- Capture: damage of the method's top 20 pairs / damage of the true top 20.
- Error: mean absolute error in asset-hours.

## same size as training

| Method | Spearman | Capture | Error |
|---|---|---|---|
| sum of single failures | 0.98 | 95% | 22.6 |
| downstream count | 0.88 | 92% | - |
| linear on graph features | 0.89 | 93% | 42.6 |
| GNN | 1.00 | 100% | 1.8 |

## about twice as large

| Method | Spearman | Capture | Error |
|---|---|---|---|
| sum of single failures | 0.99 | 95% | 15.7 |
| downstream count | 0.93 | 92% | - |
| linear on graph features | 0.94 | 94% | 46.9 |
| GNN | 1.00 | 99% | 2.5 |

## Time per case (milliseconds)

| Network | Simulator | GNN |
|---|---|---|
| 32 assets | 0.18 | 0.26 |
| 180 assets | 0.90 | 2.92 |

Times depend on the machine.

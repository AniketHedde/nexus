# Experiment results

20 generated networks per setting. Synthetic data; costs are illustrative.

Plans are optimised on single failures. Double failures are never used for optimising.

## Optimisation methods

### small network, budget 4

| Method | Outage cut, single | Outage cut, double | Assets affected | Services retained | Spend |
| --- | --- | --- | --- | --- | --- |
| random | 2.3% | 1.9% | 4.19 | 54.7% | 3.4 |
| random useful | 3.5% | 2.7% | 4.16 | 55.0% | 3.3 |
| greedy | 13.2% | 10.3% | 3.97 | 57.3% | 3.8 |
| local search | 13.8% | 11.2% | 4.05 | 56.5% | 4.0 |
| exhaustive | 13.8% | 11.2% | 4.06 | 56.4% | 4.0 |

- greedy found the best plan in 15 of 20 networks; mean gap 0.6 points, largest 4.6.
- local search found the best plan in 19 of 20 networks; mean gap 0.0 points, largest 0.4.

### small network, budget 6

| Method | Outage cut, single | Outage cut, double | Assets affected | Services retained | Spend |
| --- | --- | --- | --- | --- | --- |
| random | 3.4% | 2.8% | 4.15 | 55.2% | 5.5 |
| random useful | 5.4% | 4.2% | 4.08 | 55.9% | 5.5 |
| greedy | 18.1% | 14.5% | 3.88 | 58.5% | 5.6 |
| local search | 18.9% | 15.7% | 3.96 | 57.4% | 6.0 |
| exhaustive | 19.1% | 15.9% | 3.99 | 57.1% | 5.8 |

- greedy found the best plan in 10 of 20 networks; mean gap 1.0 points, largest 4.0.
- local search found the best plan in 15 of 20 networks; mean gap 0.1 points, largest 1.0.

### default network, budget 6

| Method | Outage cut, single | Outage cut, double | Assets affected | Services retained | Spend |
| --- | --- | --- | --- | --- | --- |
| random | 3.3% | 2.8% | 4.65 | 70.1% | 5.7 |
| random useful | 4.3% | 3.6% | 4.59 | 70.5% | 5.8 |
| greedy | 22.3% | 19.1% | 3.93 | 73.5% | 5.6 |
| local search | 22.9% | 19.4% | 3.92 | 73.7% | 6.0 |

### default network, budget 10

| Method | Outage cut, single | Outage cut, double | Assets affected | Services retained | Spend |
| --- | --- | --- | --- | --- | --- |
| random | 5.5% | 4.7% | 4.56 | 70.7% | 9.5 |
| random useful | 7.2% | 6.0% | 4.48 | 71.3% | 9.4 |
| greedy | 30.7% | 26.5% | 3.59 | 75.8% | 9.6 |
| local search | 31.4% | 27.0% | 3.49 | 76.4% | 9.9 |

## Graph measures against simulation (default size)

| Measure | Matches in the simulated top 5, average |
| --- | --- |
| betweenness | 1.9 of 5 |
| direct consumers | 3.1 of 5 |
| downstream count | 3.8 of 5 |

## Sensitivity (no upgrades, single failures)

| Factor | Value | Asset-hours lost |
| --- | --- | --- |
| spare capacity | 0.25 | 16.2% |
| spare capacity | 0.5 | 11.8% |
| spare capacity | 1.0 | 9.7% |
| spare capacity | 1.5 | 9.7% |
| redundancy | 0 | 12.2% |
| redundancy | 0.5 | 11.8% |
| redundancy | 1 | 11.8% |
| redundancy | 2 | 12.4% |
| redundancy at 150% spare | 0 | 12.2% |
| redundancy at 150% spare | 0.5 | 10.9% |
| redundancy at 150% spare | 1 | 9.7% |
| redundancy at 150% spare | 2 | 7.2% |
| backup multiplier | 0 | 12.9% |
| backup multiplier | 1 | 11.8% |
| backup multiplier | 2 | 10.6% |
| size | small | 20.5% |
| size | default | 11.8% |
| size | large | 5.9% |

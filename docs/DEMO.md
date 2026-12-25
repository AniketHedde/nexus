# Demo script (about 3 minutes)

Before recording: start NEXUS, pick the `default` scenario, press **Reset**,
and set spare capacity to 50%. Say the numbers you see on screen.

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the whole network | "Infrastructure depends on other infrastructure. NEXUS models who needs what: power, water and data." |
| 0:25 | Click **PLANT1**, press **Replay** | "One power plant fails. Watch the cascade: substations go first, then assets on backup run out hour by hour." |
| 1:00 | Point at the most critical list | "Criticality comes from simulating each failure, not just from the shape of the graph." |
| 1:20 | Budget 10, **Find plan** | "With a limited budget it picks upgrades one at a time, and explains what each one prevents." |
| 1:50 | **Show before**, then **Show after** | "Same failure, before and after the upgrades." |
| 2:15 | Copy the scenario, remove one dependency, fail an asset | "I can change the network and test the effect." |
| 2:40 | Show `experiments/results/summary.md` | "I measured it on generated networks. Greedy is good but not always optimal, and local search does better on small ones." |

End with the limits: the city is synthetic, and there is no power-flow physics.

## Questions to be ready for

- Did you try a neural network? Yes, a graph neural network. It ranked failure
  pairs in unseen networks better than the baselines, but it was slower than
  the simulator, so the app does not use it.
- Is greedy optimal? No. On small networks it matched exhaustive search in 10
  of 20 cases.
- What would you do next? Real data, capacities in real units, and plans that
  consider several failures at once.

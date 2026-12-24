# NEXUS: Infrastructure Resilience Intelligence Platform

Infrastructure systems depend on each other: a substation outage can stop a
water pump, which degrades a hospital. NEXUS models those dependencies,
simulates cascading failures and recommends upgrades within a budget.

> NEXUS is a learning project. Its results describe a simplified model of a
> synthetic network, not the safety of any real city.

![NEXUS dashboard after a substation failure](docs/dashboard.png)

## Features

- Synthetic city with 32 assets across power, water, telecom and services
- Cascading failure simulation with redundancy, backup power and overload
- Criticality ranking by simulated damage, compared with graph metrics
- Greedy upgrade planning under a budget, compared with random plans
- FastAPI backend and React + Cytoscape dashboard
- IEEE test grid topologies (through pandapower)

## Architecture

    generate.py -> model.py -> simulate.py -> analyze.py / optimize.py
                                                  |
                             React dashboard <- FastAPI <- service.py

## How the simulation works

1. An asset loses a resource when every supplier of that resource has failed.
2. Without power it runs on backup for a set number of hours, then fails.
3. Without water or data, hospitals and fire stations are degraded; other
   assets fail.
4. A supplier fails if its load for any one resource exceeds that capacity
   (by default, normal load plus 50%).
5. Failed assets are not repaired. The simulation covers 24 hours.

Full rules and assumptions: [docs/MODEL.md](docs/MODEL.md).

## Setup (Windows PowerShell)

Needs Python 3.10+ and Node.js 22.12+.

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -e ".[dev]"
    python -m pytest

Start the API, then the dashboard in a second window:

    python -m uvicorn api.main:app --reload

    cd dashboard
    npm install
    npm run dev

Dashboard: http://localhost:5173. API documentation: http://127.0.0.1:8000/docs

## Command line

    python -m nexus.simulate SUB3          # one cascade, hour by hour
    python -m nexus.analyze                # criticality ranking
    python -m nexus.optimize --budget 10   # upgrade plan
    python -m nexus.graph SUB1             # draw what depends on an asset

## Scenarios

    python -m nexus.analyze --scenario small      # also: large, fragile

A file in `scenarios/` holds generator settings (`plants`, `substations`,
`scale`, `redundancy`, `seed`) or a full network. To edit a network by hand:

    python -m nexus.generate --out data/mine.json
    python -m nexus.simulate SUB1 --scenario data/mine.json

IEEE grids need one extra package:

    python -m pip install -e ".[grid]"
    python -m nexus.benchmark case39

## Example results

Default city, spare capacity 50%:

- Losing SUB3 fails 14 assets and degrades 5, much of it after exchange
  EXC2's 8-hour backup runs out.
- With a budget of 10, the greedy plan cuts average outage by 26%. Random
  plans average 5%, and the best of 200 reached 13%.

## Experiments

Across 20 generated networks per setting ([full results](experiments/results/summary.md)):

- **Greedy is good but not optimal.** On small networks with a budget of 6 it
  found the best plan in 10 of 20; local search did in 15 of 20.
- **The benefit carries over.** Plans built from single failures also cut
  outage in double failures they were never optimised on.
- **Redundancy needs spare capacity.** With 50% spare, more second suppliers
  barely changed outage. With 150%, it fell from 12.2% to 7.2% of asset-hours.
  This depends on the model's rule that second suppliers always share load.
- **Graph shape is only a guide.** Betweenness matched 1.9 of the simulated
  top 5 critical assets on average; downstream count matched 3.8.

![Outage cut by optimisation method](experiments/results/optimisers.png)

Reproduce with `python -m experiments.run`. It took about 15 to 20 minutes on a
2-core machine.

## Known limitations

- The network is synthetic. Upgrade costs are illustrative.
- IEEE cases use connections only, not megawatts or power-flow physics.
- Demand and capacity are abstract units, not MW, litres or bandwidth.
- Greedy and local search are not guaranteed to find the best plan.
- Plans are optimised on single-asset failures only.

## Roadmap

Scenario editing in the dashboard, deployment and, only if it beats simple
baselines, a graph neural network.

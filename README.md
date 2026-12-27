# NEXUS: Infrastructure Resilience Intelligence Platform

Infrastructure systems depend on each other: a substation outage can stop a
water pump, which degrades a hospital. NEXUS models those dependencies,
simulates cascading failures and recommends upgrades within a budget.

> NEXUS is a learning project. Its results describe a simplified model of a
> synthetic network, not the safety of any real city.

**[Live demo](https://nexus-demo-hzd2.onrender.com)** (read-only; if it has been idle, the first load takes about a minute)

![NEXUS dashboard: PLANT1 failed, with the recommended upgrades applied](docs/dashboard.png)

## Why

A map of assets does not show what one failure does to the rest. Two
substations can look alike and still differ greatly in how much depends on
them. NEXUS helps to explore two questions: which failures do the most damage,
and where should a limited upgrade budget go? Its intended use is learning and
demonstration, not planning real infrastructure.

## Features

- Synthetic city networks across power, water, telecom and services
- Scenario editing: copy a network, add or remove assets and dependencies
- Before and after comparison of an upgrade plan
- Cascading failure simulation with redundancy, backup power and overload
- Criticality ranking by simulated damage, compared with graph metrics
- Upgrade planning under a budget: greedy, local search and random baselines
- FastAPI backend and React + Cytoscape dashboard
- IEEE test grid topologies (through pandapower)

## Tech stack

| Part | Built with |
|---|---|
| Model, simulation, optimisation | Python, NetworkX |
| API | FastAPI, Uvicorn |
| Dashboard | React, Cytoscape.js, Vite |
| Experiments and neural network | NumPy, Matplotlib |
| Tests and delivery | pytest, Playwright, GitHub Actions, Docker |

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

## How criticality is ranked

Each asset is failed on its own and the cascade is simulated. Its damage is the
number of other assets that fail, plus half of those that are degraded. The
ranking also shows how well three graph-only measures (direct consumers,
downstream count and betweenness) would have picked the same top assets.

## How upgrades are chosen

The score to lower is outage: asset-hours lost over 24 hours, averaged over
every single-asset failure, with a degraded asset counting half.

| Upgrade | Cost |
|---|---|
| Second supplier for a resource | 3 |
| 12 more hours of backup power | 2 |
| 50% more capacity | 2 |

- **Greedy** (used by the dashboard) repeatedly buys the upgrade with the
  largest improvement per unit of cost.
- **Local search** starts from the greedy plan and swaps upgrades while the
  score improves.
- **Exhaustive search** tries every plan and is practical only for small
  networks. It is the reference for how far the other two are from optimal.

The dashboard explains each chosen upgrade by removing it from the plan and
listing the failures that come back.

## Quick start with Docker

Needs only Docker. Run these in the project folder, then open
http://localhost:8000.

    docker build -t nexus .
    docker run --rm -p 127.0.0.1:8000:8000 -v nexus-data:/app/data nexus

Your scenarios are kept in the `nexus-data` volume.

## Setup without Docker (Windows PowerShell)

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

## Using the dashboard

1. Choose a scenario, then click an asset to fail it. **Replay** shows the
   cascade hour by hour.
2. Enter a budget and press **Find plan**. New links are drawn dashed.
3. With an asset failed, use **Show before** and **Show after** to compare.
4. Built-in scenarios are read-only. **Copy** one to add or remove assets and
   dependencies; each change is saved straight away. Removing an asset also
   removes its dependencies.

A 3-minute walkthrough is in [docs/DEMO.md](docs/DEMO.md).

## API

| Method and path | What it does |
|---|---|
| `GET /scenarios` | list scenarios |
| `GET /scenarios/{name}` | full network of one scenario |
| `POST /scenarios` | create a user scenario |
| `PUT`, `DELETE /scenarios/{name}` | change or delete a user scenario |
| `GET /city`, `GET /ranking` | network and criticality ranking |
| `POST /simulate` | run a cascade, optionally with upgrades |
| `POST /optimize` | recommend upgrades within a budget |

Errors answer with `{"detail": ...}`.

| Setting (environment variable) | Default |
|---|---|
| `NEXUS_DATA`: where user scenarios are saved | `data` |
| `NEXUS_CORS_ORIGINS`: allowed browser origins, comma-separated | `http://localhost:5173` |
| `NEXUS_OPTIMIZE_SECONDS`: time limit for the upgrade search | `120` |
| `NEXUS_READ_ONLY`: `1` turns on public demo mode | off |
| `NEXUS_EDIT_PASSWORD`: owner password for editing in demo mode (12+ characters) | none |

The API has no login. Run it on your own machine, or add authentication before
putting it on the internet, or use demo mode, which turns editing off
([docs/DEPLOY.md](docs/DEPLOY.md)).

## Tests

    python -m pytest

The browser test needs NEXUS running (the Docker commands above will do):

    python -m pip install playwright
    python -m playwright install chromium
    python e2e/workflow.py http://127.0.0.1:8000

GitHub Actions runs the Python tests, builds the dashboard, and runs the browser
test against the Docker image.

## Project layout

    nexus/        model, simulation, analysis, optimisation, scenarios
    api/          FastAPI app
    dashboard/    React + Cytoscape
    scenarios/    built-in networks
    experiments/  configs, runner and results
    tests/, e2e/  unit, API and browser tests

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

## Can a neural network replace the simulator?

A small graph neural network (written in NumPy) was trained on failures in 200
generated networks, then asked to rank every failure pair in networks it had
never seen ([full results](experiments/results/surrogate/summary.md)).

| Method | Rank correlation, same size | Twice as large |
|---|---|---|
| GNN | 1.00 | 1.00 |
| Sum of single failures | 0.98 | 0.99 |
| Linear model on graph features | 0.89 | 0.94 |
| Downstream count | 0.88 | 0.93 |

It learned the cascade rules closely, with an average error of about 2
asset-hours, and carried them to larger networks. **It is still not used in the
app:** it was slower than the simulator (2.9 ms against 0.9 ms per case on 180
assets) and, unlike the simulator, can be wrong.

![Ranking quality by method](experiments/results/surrogate/comparison.png)

Reproduce with `python -m experiments.surrogate` (more than an hour on a 2-core
machine; add `--quick` for a smoke run). The test networks come from the same
generator as the training ones, at one spare-capacity setting, so this says
nothing about real infrastructure.

## Known limitations

- The network is synthetic. Upgrade costs are illustrative.
- The dashboard cannot change an existing asset. To change its backup hours,
  remove and add it again, or edit the scenario file.
- IEEE cases use connections only, not megawatts or power-flow physics.
- Demand and capacity are abstract units, not MW, litres or bandwidth.
- Greedy and local search are not guaranteed to find the best plan.
- Plans are optimised on single-asset failures only.

## Roadmap

Testing on networks that are not from the generator.

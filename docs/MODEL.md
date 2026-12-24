# Simulation model

## Network
An asset (node) has a type, backup hours and optional demand and capacity per
resource. A dependency (edge) points from supplier to consumer and carries
power, water or data.

## Rules
| Rule | Behaviour |
| --- | --- |
| Several suppliers of one resource | OR: one working supplier is enough |
| Several different resources | AND: each one is needed |
| Power lost | Backup runs for `backup_hours`, then the asset fails |
| Water or data lost | Hospitals and fire stations are degraded; others fail |
| Demand | 1 unit per resource unless set, split equally between working suppliers |
| Capacity | Set value, or normal load x (1 + margin), per resource |
| Overload | Load above capacity in any one resource fails the whole asset |
| Repair | None. Failure is permanent |
| Time | Whole hours, 0 to 24. Effects without backup happen in the same hour |

## Restriction: no loops within one resource
`A -> B -> A` for power is rejected, because the two would keep each other
powered with no real source. Loops across resources are allowed (a tower needs
power from an asset that needs the tower's data).

## Simplifications
- A backed-up second supplier carries its share all the time, not on standby.
- Degraded assets still draw their full demand.
- A failed asset draws nothing.
- Backup covers power only. There is no water storage.
- There is no power-flow physics.
- Backup longer than 24 hours never runs out within a simulation.

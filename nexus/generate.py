"""Generate a small synthetic city. Run: python -m nexus.generate"""

import argparse
import random

from nexus.model import City, Node


def make(city, prefix, count, kind, sector, backup_hours=0) -> list[str]:
    ids = [f"{prefix}{i}" for i in range(1, count + 1)]
    for node_id in ids:
        city.add_node(Node(node_id, kind, sector, backup_hours=backup_hours))
    return ids


def feed(city, rng, consumers, suppliers, carries, redundancy=0.0) -> None:
    """One supplier each; with probability `redundancy`, a second one."""
    for consumer in consumers:
        count = 2 if rng.random() < redundancy and len(suppliers) > 1 else 1
        for supplier in rng.sample(suppliers, count):
            city.connect(supplier, consumer, carries)


def add_services(city, subs, rng, scale=1, redundancy=1.0) -> None:
    """Add water, telecom and emergency services powered by `subs`.

    `scale` multiplies how many there are; `redundancy` multiplies the chance
    of a second supplier.
    """
    def count(base):
        return max(1, round(base * scale))

    def chance(base):
        return min(1.0, base * redundancy)

    treatments = make(city, "WTP", count(2), "treatment_plant", "water")
    pumps = make(city, "PUMP", count(6), "pump", "water")
    exchanges = make(city, "EXC", count(2), "exchange", "telecom", backup_hours=8)
    towers = make(city, "TOWER", count(8), "cell_tower", "telecom", backup_hours=4)
    hospitals = make(city, "HOSP", count(3), "hospital", "service", backup_hours=8)
    fire = make(city, "FIRE", count(3), "fire_station", "service", backup_hours=2)

    feed(city, rng, treatments + pumps + exchanges + towers, subs, "power", chance(0.2))
    feed(city, rng, hospitals + fire, subs, "power", chance(0.3))
    feed(city, rng, pumps, treatments, "water")
    feed(city, rng, towers, exchanges, "data")
    feed(city, rng, pumps, towers, "data")
    feed(city, rng, hospitals + fire, pumps, "water", chance(0.3))
    feed(city, rng, hospitals + fire, towers, "data", chance(0.5))


def generate_city(seed: int = 42, plants: int = 2, substations: int = 6,
                  scale: float = 1, redundancy: float = 1.0) -> City:
    if plants < 1 or substations < 1:
        raise ValueError("need at least one power plant and one substation")
    if not (0 < scale <= 10 and 0 <= redundancy <= 5):
        raise ValueError("scale must be in (0, 10], redundancy in [0, 5]")
    rng = random.Random(seed)  # same settings -> same city
    city = City()
    plant_ids = make(city, "PLANT", plants, "power_plant", "power")
    subs = make(city, "SUB", substations, "substation", "power")
    feed(city, rng, subs, plant_ids, "power", min(1.0, 0.3 * redundancy))
    add_services(city, subs, rng, scale, redundancy)
    return city


def main() -> None:
    parser = argparse.ArgumentParser(description="Save a network to a file you can edit")
    parser.add_argument("--scenario", default="default", help="name or file")
    parser.add_argument("--out", default="data/city.json")
    args = parser.parse_args()

    from nexus.scenario import load_scenario  # imported here: it imports us

    try:
        city = load_scenario(args.scenario)
    except ValueError as error:
        parser.error(str(error))
    city.save(args.out)
    print(f"Saved {args.out}: {len(city.nodes)} nodes, {len(city.edges)} edges")


if __name__ == "__main__":
    main()

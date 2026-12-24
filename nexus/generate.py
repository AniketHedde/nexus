"""Generate a small synthetic city. Run: python -m nexus.generate"""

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


def add_services(city, subs, rng, scale=1) -> None:
    """Add water, telecom and emergency services powered by `subs`."""
    treatments = make(city, "WTP", 2 * scale, "treatment_plant", "water")
    pumps = make(city, "PUMP", 6 * scale, "pump", "water")
    exchanges = make(city, "EXC", 2 * scale, "exchange", "telecom", backup_hours=8)
    towers = make(city, "TOWER", 8 * scale, "cell_tower", "telecom", backup_hours=4)
    hospitals = make(city, "HOSP", 3 * scale, "hospital", "service", backup_hours=8)
    fire = make(city, "FIRE", 3 * scale, "fire_station", "service", backup_hours=2)

    feed(city, rng, treatments + pumps + exchanges + towers, subs, "power", 0.2)
    feed(city, rng, hospitals + fire, subs, "power", 0.3)
    feed(city, rng, pumps, treatments, "water")
    feed(city, rng, towers, exchanges, "data")
    feed(city, rng, pumps, towers, "data")
    feed(city, rng, hospitals + fire, pumps, "water", 0.3)
    feed(city, rng, hospitals + fire, towers, "data", 0.5)


def generate_city(seed: int = 42) -> City:
    rng = random.Random(seed)  # same seed -> same city
    city = City()
    plants = make(city, "PLANT", 2, "power_plant", "power")
    subs = make(city, "SUB", 6, "substation", "power")
    feed(city, rng, subs, plants, "power", 0.3)
    add_services(city, subs, rng)
    return city


def main() -> None:
    city = generate_city()
    city.save("data/city.json")
    print(f"Saved data/city.json: {len(city.nodes)} nodes, {len(city.edges)} edges")


if __name__ == "__main__":
    main()

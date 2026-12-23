"""Generate a small synthetic city. Run: python -m nexus.generate"""

import random
from collections import Counter

from nexus.model import City, Node

HEADROOM = 1.25  # capacity = load * HEADROOM


def generate_city(seed: int = 42) -> City:
    rng = random.Random(seed)  # same seed -> same city
    city = City()

    def make(prefix, count, kind, sector, backup_hours=0):
        ids = [f"{prefix}{i}" for i in range(1, count + 1)]
        for node_id in ids:
            city.add_node(Node(node_id, kind, sector, backup_hours=backup_hours))
        return ids

    plants = make("PLANT", 2, "power_plant", "power")
    subs = make("SUB", 6, "substation", "power")
    treatments = make("WTP", 2, "treatment_plant", "water")
    pumps = make("PUMP", 6, "pump", "water")
    exchanges = make("EXC", 2, "exchange", "telecom", backup_hours=8)
    towers = make("TOWER", 8, "cell_tower", "telecom", backup_hours=4)
    hospitals = make("HOSP", 3, "hospital", "service", backup_hours=8)
    fire = make("FIRE", 3, "fire_station", "service", backup_hours=2)

    def feed(consumers, suppliers, carries, redundancy=0.0):
        """One supplier each; with probability `redundancy`, a second one."""
        for consumer in consumers:
            count = 2 if rng.random() < redundancy else 1
            for supplier in rng.sample(suppliers, count):
                city.connect(supplier, consumer, carries)

    feed(subs, plants, "power", redundancy=0.3)
    feed(treatments + pumps + exchanges + towers, subs, "power", redundancy=0.2)
    feed(hospitals + fire, subs, "power", redundancy=0.3)
    feed(pumps, treatments, "water")
    feed(towers, exchanges, "data")
    feed(pumps, towers, "data")
    feed(hospitals + fire, pumps, "water", redundancy=0.3)
    feed(hospitals + fire, towers, "data", redundancy=0.5)

    # Load = number of assets served (at least 1).
    served = Counter(e.supplier for e in city.edges)
    for node in city.nodes.values():
        node.load = float(max(served[node.id], 1))
        node.capacity = node.load * HEADROOM

    return city


def main() -> None:
    city = generate_city()
    city.save("data/city.json")
    print(f"Saved data/city.json: {len(city.nodes)} nodes, {len(city.edges)} edges")


if __name__ == "__main__":
    main()

import numpy as np

from experiments.surrogate import (GNN, Network, capture, spearman,
                                   training_data)
from nexus.generate import generate_city
from nexus.optimize import outage
from nexus.simulate import simulate


def test_labels_match_the_optimiser_score():
    network = Network(generate_city(3))
    for case in [("SUB1",), ("PLANT1", "WTP1"), ("EXC1", "SUB3")]:
        lost = network.lost(case)[None]
        expected = outage(simulate(network.city, list(case)))
        assert np.isclose(network.outage(lost, [case])[0], expected)


def test_gradients_match_finite_differences():
    network, x, labels = training_data([7], 40)[0]
    model = GNN(hidden=5, layers=3, seed=1)
    x, labels = x[-6:], labels[-6:]
    _, grads = model.loss_and_gradients(x, network.adjacency, labels)
    rng = np.random.default_rng(0)
    step = 1e-6
    for name, values in model.p.items():
        index = tuple(rng.integers(size) for size in values.shape)
        original = values[index]
        values[index] = original + step
        up, _ = model.loss_and_gradients(x, network.adjacency, labels)
        values[index] = original - step
        down, _ = model.loss_and_gradients(x, network.adjacency, labels)
        values[index] = original
        assert np.isclose(grads[name][index], (up - down) / (2 * step), atol=1e-7), name


def test_training_reduces_the_error_and_repeats_exactly():
    data = training_data([1, 2], 48)
    first = GNN(hidden=8, layers=3).train(data, epochs=4)
    again = GNN(hidden=8, layers=3).train(data, epochs=4)
    assert first[-1] < first[0]
    assert first == again


def test_metrics():
    truth = np.array([5.0, 3.0, 3.0, 1.0])
    assert spearman(truth, truth) == 1
    assert capture(truth, truth, top=2) == 1
    assert capture(truth, -truth, top=2) == 0.5

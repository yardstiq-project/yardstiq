from yardstiq.sdk import algorithm
from yardstiq.object import Module
from yardstiq.sdk import Store


@algorithm(problem="qaoa", version="test", requirements=["qiskit", "numpy", "quark-framework", "quark-plugin-tsp"])
def example_source(_) -> list[Module]:
    """"""

    dataset_loader = Store["dataset_loader"]
    data_loading = Store["data_loading"]
    matrix = Store["create_matrix"]
    create_circ = Store["create_circuit"]
    run = Store["run_circuit"]

    return [dataset_loader, data_loading, matrix, create_circ, run]

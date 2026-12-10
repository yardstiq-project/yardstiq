from ..yardstiq.algorithm.example_algo_source import example_source
from ..yardstiq.module.example_modules_source import (
    create_circuit,
    run_circuit,
    dataset_loader,
    data_loading,
    create_matrix,
)

LIST_ALGORITHMS = [example_source]

LIST_MODULES = [
    create_circuit,
    run_circuit,
    data_loading,
    dataset_loader,
    create_matrix,
]

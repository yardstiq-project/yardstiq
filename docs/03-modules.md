# Creating and Managing Modules

A **Module** is an atomic step in a quantum benchmark workflow—such as generating or loading data, building a Hamiltonian matrix, transpiling a quantum circuit, or sampling shots through `qall`.

---

## The `@module` Decorator

Modules are Python functions decorated with `@module` from `yardstiq.sdk.module`.

### Decorator Signature & Rules
```python
@module(
    version: str = ...,        # REQUIRED: non-empty version string (stored lowercase)
    name: str = None,          # Optional: defaults to the function name (stored lowercase)
    tags: list[str] = None,    # Optional: search tags (normalized to lowercase)
    **kwargs                   # Optional: dependencies (requirements=[...]) & hardware constraints
)
```

* **Mandatory Arguments**: `@module` must always be called with parentheses and a non-empty `version` string (e.g., `@module(version="1.0")` or `@module(version="latest")`).
* **Automatic Normalization**: `name`, `version`, and every tag in `tags` are automatically normalized to **lowercase** when registered.
* **Local Imports**: Place heavy third-party imports (`numpy`, `qiskit`, `scipy`) *inside* the function body so Yardstiq can load module definitions cleanly during registration.
* **Hardware Constraints & Metadata (`**kwargs`)**: Pass execution requirements (`requirements=["qiskit", "numpy"]`) and QPU constraints (such as `min_qubits=2` or `max_shots=10000`) directly as keyword arguments. The Engine evaluates these constraints against target QPUs during `ys run`.

---

## Step-by-Step Workflow: Creating & Registering Modules

### Step 1: Write Your Module Source File
Create a Python file (for example, `my_modules.py`) containing one or more `@module`-decorated functions:

```python
from yardstiq.sdk.module import module
import qall


@module(version="1.0")
def dataset_loader(config=None):
    return 5 if config is None else int(config)


@module(
    tags=["dense"],
    version="1.0",
    requirements=["numpy"],
    min_qubits=2,
)
def create_matrix(dataset):
    import numpy as np

    size = max(max(u, v) for u, v, _ in dataset["content"]) + 1
    matrix = np.zeros((size, size))
    for u, v, weight in dataset["content"]:
        matrix[u, v] = weight
        matrix[v, u] = weight
    return matrix


@module(
    tags=["QAOA", "circuit"],
    version="1.0",
    requirements=["qiskit", "numpy"],
    min_qubits=2,
)
def create_circuit(matrix):
    import numpy as np
    from qiskit import transpile
    from qiskit.circuit.library import QAOAAnsatz
    from qiskit.quantum_info import SparsePauliOp

    n_qubits = matrix.shape[0]
    pauli_list = []
    for i in range(n_qubits):
        for j in range(i + 1, n_qubits):
            if matrix[i, j] != 0:
                pauli_str = ["I"] * n_qubits
                pauli_str[i] = "Z"
                pauli_str[j] = "Z"
                pauli_list.append(("".join(pauli_str[::-1]), float(matrix[i, j])))

    hamiltonian = SparsePauliOp.from_list(pauli_list)
    ansatz = QAOAAnsatz(hamiltonian, reps=1)
    params = np.random.uniform(0, 2 * np.pi, ansatz.num_parameters)
    circuit = transpile(
        ansatz.assign_parameters(params),
        basis_gates=["rx", "ry", "rz", "cx", "h"],
    )
    circuit.measure_all()
    return circuit


@module(
    version="1.0",
    tags=["local"],
    requirements=["qiskit", "qiskit-aer"],
)
def run_circuit(circuit):
    res = qall.sample(circuit, 30)
    return dict(res.get_counts())
```

### Step 2: Register the Modules in the Store (`ys module add`)
Push the modules to the Qall registry and index them in your local Store. You can attach extra runtime package dependencies across all modules in the file using `-r` / `--requirement`:

```bash
ys module add ./my_modules.py -r numpy -r qiskit
```

**Example Output:**
```text
✔ Successfully added dataset_loader to local database (b4c9a289323b21a01c3e940f150eb9b8)
✔ Successfully added create_matrix to local database (9f86d081884c7d659a2feaa0c55ad015)
✔ Successfully added create_circuit to local database (4b227777d4dd1fc61c6f884f48641d02)
✔ Successfully added run_circuit to local database (e3b0c44298fc1c149afbf4c8996fb924)
```

### Step 3: List Registered Modules (`ys module ls`)
Verify that your modules appear in the Store along with their 8-character short ID, normalized version, tags, and registry hash:

```bash
ys module ls
```

**Example Output:**
```text
                                     Registered Modules
╭────────────────┬──────────┬─────────┬───────────────┬──────────────────────────────────╮
│ Name           │ ID       │ Version │ Tags          │ Hash                             │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ dataset_loader │ 3a1f9c2e │ 1.0     │ -             │ b4c9a289323b21a01c3e940f150eb9b8 │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ create_matrix  │ 7d8e4b10 │ 1.0     │ dense         │ 9f86d081884c7d659a2feaa0c55ad015 │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ create_circuit │ e5b20d91 │ 1.0     │ qaoa, circuit │ 4b227777d4dd1fc61c6f884f48641d02 │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ run_circuit    │ 1f44a8c3 │ 1.0     │ local         │ e3b0c44298fc1c149afbf4c8996fb924 │
╰────────────────┴──────────┴─────────┴───────────────┴──────────────────────────────────╯
```

### Step 4: Inspect Module Details & Hardware Constraints (`ys module info`)
Query a module by its **name** or **ID** to inspect its full UUID, Qall hash, tags, and extracted hardware constraints:

```bash
ys module info 7d8e4b10
```

**Example Output (with constraints):**
```text
╭─────────────────────────────────────────────────────────────────────────────────────╮
│ create_matrix (1.0)                                                                 │
│ ID: 7d8e4b10-4c9a-4f1b-9e2d-8a1b2c3d4e5f  |  Hash: 9f86d081884c7d659a2feaa0c55ad015 │
│ Tags: dense                                                                         │
╰─────────────────────────────────────────────────────────────────────────────────────╯
╭─ Hardware Constraints ─╮
│  Min qubits :  2       │
╰────────────────────────╯
```

If a module defines no QPU constraints (e.g., `ys module info dataset_loader`), the constraints panel displays:
```text
╭─ Hardware Constraints ─────────────╮
│  Status :  No hardware constraints │
╰────────────────────────────────────╯
```

### Step 5: Delete or Clear Modules (Maintenance)
```bash
# Remove a single module by ID or name
ys module delete 7d8e4b10

# Wipe all registered modules from the local database without confirmation prompt
ys module clear --yes
```
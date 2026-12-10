# Creating, Registering, and Running Algorithms

An **Algorithm** binds a **Problem** category to an ordered pipeline of **Store Modules** (`list[Module]`). Yardstiq versions every algorithm explicitly and validates its aggregated hardware constraints against the target QPU before executing a benchmark.

---

## The `@algorithm` Decorator

Algorithms are decorated with `@algorithm` from `yardstiq.sdk.algorithm`:

```python
@algorithm(
    version: str,        # REQUIRED: non-empty version string (e.g., "1", "2.0-noiseless")
    problem: str,        # Problem category solved by this algorithm (e.g., "max_cut")
    **metadata           # Optional: extra dependencies (requirements=[...]) & constraints
)
def my_strategy(_) -> list[Module]:
    ...
```

### Naming & Return Contract
* **Return Type Enforcement**: The decorated function **must** return a non-empty `list[Module]` fetched from `Store`. Returning anything else raises a `TypeError`.
* **Canonical Identifier**: Yardstiq automatically constructs a lowercase canonical algorithm name using the pattern:
  ```text
  <problem>:<function_name>:<version>
  ```
  For example, function `qaoa_solver` with `problem="max_cut"` and `version="1"` is registered as `max_cut:qaoa_solver:1` (with internal version tag `qaoa_solver:1`).

---

## End-to-End Workflow: From `ys module ls` to `ys run`

Follow these six steps to build, register, verify, and execute a new benchmark algorithm.

### Step 1: Check Available Modules in the Store (`ys module ls`)
Before writing your algorithm, inspect the Store to verify the exact names and versions of the modules you plan to chain:

```bash
ys module ls
```

```text
                                     Registered Modules
╭────────────────┬──────────┬─────────┬───────────────┬──────────────────────────────────╮
│ Name           │ ID       │ Version │ Tags          │ Hash                             │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ dataset_loader │ 3a1f9c2e │ 1.0     │ -             │ b4c9a289323b21a01c3e940f150eb9b8 │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ data_loading   │ 6c09e2a1 │ 1.0     │ local         │ 1d29e8f4a0c3b7e65432198765fedcba │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ create_matrix  │ 7d8e4b10 │ 1.0     │ dense         │ 9f86d081884c7d659a2feaa0c55ad015 │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ create_circuit │ e5b20d91 │ 1.0     │ qaoa, circuit │ 4b227777d4dd1fc61c6f884f48641d02 │
├────────────────┼──────────┼─────────┼───────────────┼──────────────────────────────────┤
│ run_circuit    │ 1f44a8c3 │ 1.0     │ local         │ e3b0c44298fc1c149afbf4c8996fb924 │
╰────────────────┴──────────┴─────────┴───────────────┴──────────────────────────────────╯
```

### Step 2: Write the Algorithm File (`my_algo.py`)
Assemble the modules in execution order using `Store`:

```python
from yardstiq.object import Module
from yardstiq.sdk import Store
from yardstiq.sdk.algorithm import algorithm


@algorithm(
    problem="sample_algo",
    version="1",
    requirements=["qiskit", "numpy"],
)
def qaoa_pipeline(_) -> list[Module]:
    """End-to-end QAOA pipeline for sample_algo."""
    dataset_loader = Store["dataset_loader", "1.0"]
    data_loading   = Store["data_loading", "1.0"]
    matrix         = Store["create_matrix", "1.0"]
    create_circ    = Store["create_circuit", "1.0"]
    run            = Store["run_circuit", "1.0"]

    return [dataset_loader, data_loading, matrix, create_circ, run]
```

### Step 3: Register the Algorithm (`ys algorithm add`)
Import the algorithm file for your target Problem, optionally passing extra package requirements with `-r`:

```bash
ys algorithm add sample_algo ./my_algo.py -r qiskit-aer
```

**Example Output:**
```text
✔ Successfully added sample_algo:qaoa_pipeline:1 to local database (7c4a8d09ca3762af61e59520943dc264)
```

### Step 4: Verify Registration (`ys algorithm ls`)
List all registered algorithms grouped by **Problem**:

```bash
ys algorithm ls
```

**Example Output:**
```text
                                        Registered Algorithms
╭─────────────┬──────────┬─────────────────────────────┬──────────────────────────────────╮
│ Problem     │ ID       │ Name                        │ Hash                             │
├─────────────┼──────────┼─────────────────────────────┼──────────────────────────────────┤
│ sample_algo │ 8b3d1e7a │ sample_algo:qaoa_pipeline:1 │ 7c4a8d09ca3762af61e59520943dc264 │
╰─────────────┴──────────┴─────────────────────────────┴──────────────────────────────────╯
```

### Step 5: Inspect Algorithm Metadata & Constraints (`ys algorithm info`)
Inspect the registered algorithm by its short ID, full UUID, or canonical name to verify its hash and aggregated hardware constraints across its constituent modules:

```bash
ys algorithm info 8b3d1e7a
```

**Example Output:**
```text
╭─────────────────────────────────────────────────────────────────────────────────────╮
│ sample_algo:qaoa_pipeline:1 (qaoa_pipeline:1)                                       │
│ ID: 8b3d1e7a-2f10-4a8c-b912-0f9e8d7c6b5a  |  Hash: 7c4a8d09ca3762af61e59520943dc264 │
╰─────────────────────────────────────────────────────────────────────────────────────╯
╭─ Hardware Constraints ─╮
│  Min qubits :  2       │
╰────────────────────────╯
```

### Step 6: Execute the Benchmark (`ys run`)
Run the Problem with a Dataset on a target QPU or local emulator:

```bash
ys run sample_algo dataset.json LOCAL-AER --local -c "max-shot 10"
```

**Standard Output:**
```text
✔ Workflow terminated run.
---- Artefact: a1b2c3d4e5f60718293a4b5c6d7e8f90
```

**Debug Output (`--debug`):**
Adding `--debug` reveals how the Engine validates your algorithm's constraints against the selected QPU before running:

```bash
ys run sample_algo dataset.json LOCAL-AER --local -c "max-shot 10" --debug
```

```text
[DEBUG] Initiating compilation run for: sample_algo, dataset.json, LOCAL-AER
╭──── Selected Resource ────╮
│       Name  LOCAL-AER     │
│       Type  emulator      │
│     Qubits  32            │
╰───────────────────────────╯
     sample_algo:qaoa_pipeline:1 on LOCAL-AER -> COMPATIBLE
┏━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━┓
┃ Constraint ┃ Required ┃ QPU Spec ┃ Status ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━┩
│ min_qubits │        2 │       32 │  True  │
└────────────┴──────────┴──────────┴────────┘
[DEBUG] Algorithm selected: sample_algo:qaoa_pipeline:1 (hash: 7c4a8d09ca3762af61e59520943dc264)
✔ Workflow terminated run.
---- Artefact: a1b2c3d4e5f60718293a4b5c6d7e8f90
```

---

## Removing or Resetting Algorithms

```bash
# Delete a specific algorithm by ID or canonical name
ys algorithm delete 8b3d1e7a

# Clear all registered algorithms without interactive prompt
ys algorithm clear --yes
```
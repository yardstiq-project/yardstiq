# CLI Reference (`ys`)

The `ys` command-line tool (also runnable via `python -m yardstiq.cli.main_cli`) orchestrates workspace setup, Store management, provider authentication, and benchmark execution.

---

## Command Overview

| Command Group | Subcommands | Purpose |
| :--- | :--- | :--- |
| `ys init` | — | Pushes built-in modules and algorithms to the Qall registry and initializes the local database. |
| `ys reset` | `--yes` / `-y` | Clears all registered modules and algorithms from the local database. |
| `ys run` | — | Compiles an Instance, checks QPU hardware compatibility, selects an Algorithm, and executes the workflow. |
| `ys module` | `add`, `ls`, `info`, `delete`, `clear` | Registers, lists, inspects, and removes Store modules. |
| `ys algorithm` | `add`, `ls`, `info`, `delete`, `clear` | Registers, lists, inspects, and removes Problem algorithms. |
| `ys provider` | `login`, `logout` | Manages cloud provider and Qall registry credentials. |
| `ys resource` | `ls`, `info` | Lists and inspects remote QPUs and local emulators. |

---

## Running Benchmarks (`ys run`)

### Syntax
```bash
ys run <PROBLEM> <DATASET> <QPU> [OPTIONS]
```

### Options
* **`-c, --config TEXT`**: Space- or `=`-separated execution hyperparameters (e.g., `-c "max-shot 10"` or `-c "max-shot=100 max-depth=5"`).
* **`-l, --local`**: Executes the entire workflow locally using a local emulator resource.
* **`--classic-local`**: Runs classical pipeline steps locally while dispatching quantum tasks to a remote QPU *(mutually exclusive with `--local`)*.
* **`--engine TEXT`**: Execution engine to use (defaults to `"qall"`).
* **`--debug`**: Prints detailed compilation traces, a **Selected Resource** summary panel, and per-algorithm **Compatibility** tables.

### Examples
```bash
# Full local run on Qiskit Aer with custom shot count
ys run exemple_algorithm dataset.json LOCAL-AER --local -c "max-shot 10"

# Hybrid run: classical pre/post-processing locally, quantum sampling on a remote QPU
ys run sample_algo dataset.json EMU-QSIM-8C-64M -c "max-shot 10" --classic-local

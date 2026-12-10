# Providers, Qall Authentication, and Resources

Yardstiq relies on **Qall** to authenticate against remote quantum cloud providers, synchronize modules and algorithms with content-addressed registries, and query live hardware specifications.

---

## Authenticating with Compute Providers (`ys provider`)

### Log In to a Cloud Provider
Use `ys provider login <PROVIDER_NAME>` (e.g., `scaleway`, `braket`, `qbraid`, `azure`). You can pass provider-specific credential flags directly on the command line or let Yardstiq prompt you interactively for any missing fields:

```bash
# Non-interactive login passing arbitrary provider flags
ys provider login scaleway --project-id=XYZ --secret-key=ABC

# Interactive login (prompts securely for required fields, hiding secrets)
ys provider login scaleway
```

### Authenticate Against a Custom Qall Registry
Use `-r` / `--registry` during login to authenticate simultaneously against a content-addressed Qall registry domain:

```bash
ys provider login scaleway --registry [https://registry.example.com](https://registry.example.com) --project-id=XYZ --secret-key=ABC
```

**Example Output:**
```text
✔ Successfully authenticated on scaleway.
✔ Successfully authenticated on [https://registry.example.com](https://registry.example.com).
```

### Log Out
Drop the currently active compute provider credentials:

```bash
ys provider logout
```

```text
✔ Dropped provider credentials successfully from scaleway.
```

---

## Discovering & Inspecting Resources (`ys resource`)

A **Resource** represents an emulator or physical QPU available either locally (`--local` / `-l`) or through your authenticated cloud provider.

### List Local Resources (`ys resource ls --local`)
```bash
ys resource ls --local
```

**Example Output:**
```text
╭──────────────────────────────┬──────────────┬──────────┬──────────┬────────────┬────────────╮
│ NAME                         │ AVAILABILITY │ PROVIDER │ TYPE     │ MODALITY   │ TOPOLOGY   │
├──────────────────────────────┼──────────────┼──────────┼──────────┼────────────┼────────────┤
│ LOCAL-AER                    │ available    │ local    │ emulator │ gate_based │ all_to_all │
╰──────────────────────────────┴──────────────┴──────────┴──────────┴────────────┴────────────╯
```

### List Remote Provider Resources (`ys resource ls`)
Once authenticated via `ys provider login`, omit `--local` to list cloud emulators and physical QPUs (automatically grouped by `emulator` and `physical` types):

```bash
ys resource ls
```

**Example Output:**
```text
╭──────────────────────────────┬──────────────┬──────────┬──────────┬────────────┬────────────╮
│ NAME                         │ AVAILABILITY │ PROVIDER │ TYPE     │ MODALITY   │ TOPOLOGY   │
├──────────────────────────────┼──────────────┼──────────┼──────────┼────────────┼────────────┤
│ EMU-AER-16C-128M             │ available    │ scaleway │ emulator │ gate_based │ all_to_all │
├──────────────────────────────┼──────────────┼──────────┼──────────┼────────────┼────────────┤
│ QPU-ASCELLA-6PQ              │ available    │ scaleway │ physical │linear_optic│    ....    │
╰──────────────────────────────┴──────────────┴──────────┴──────────┴────────────┴────────────╯
```

### Inspect a Specific Resource (`ys resource info`)
Display full hardware specifications (model, qubit count, modality, technology, topology, shot/operation limits, mid-circuit measurement/reset support, native gateset) alongside pricing details:

```bash
ys resource info "LOCAL-AER" --local
```

**Example Output:**
```text
╭─────────────────────────────────────────────────────────────╮
│ LOCAL-AER (local-aer-01)                                    │
│ Provider: local  |  Region: N/A  |  Availability: available │
│ Local Qiskit Aer quantum circuit emulator                   │
╰─────────────────────────────────────────────────────────────╯
╭───────────────────── QPU Spec ─────────────────────╮ ╭───────── Pricing ─────────╮
│  Model :       aer_simulator                       │ │  Cost :  Free / Included  │
│  Type :        emulator                            │ ╰───────────────────────────╯
│  Qubits :       32 qubits                          │
│  Modality :    gate_based                          │
│  Technology :  unknown                             │
│  Topology :    all_to_all                          │
│  Limits :      100 000 shots | 10 000 ops          │
│  Features :    MCM: Yes | Reset: Yes | Bookable: No│
│  Gateset :     cx, h, rx, ry, rz, id               │
╰────────────────────────────────────────────────────╯
```
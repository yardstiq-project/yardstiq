from types import SimpleNamespace
from unittest.mock import MagicMock
from typer.testing import CliRunner

import yardstiq.cli.main_cli as main_mod
from yardstiq.cli.main_cli import app

runner = CliRunner()


def _make_engines(compatible: bool = True):
    """Helper créant un couple (store_engine, runner_engine) mocké."""
    fake_store = MagicMock()
    fake_store.name = "qall_store"
    fake_store.type = SimpleNamespace(value="qall")

    fake_runner = MagicMock()
    fake_runner.name = "qall_runner"
    fake_runner.type = "qall"
    fake_runner.__and__.return_value = compatible

    return fake_store, fake_runner


def test_root_no_args_shows_help():
    result = runner.invoke(app, [])
    assert result.exit_code in (0, 2)
    assert "Usage:" in result.output


def test_run_rejects_mutually_exclusive_local_flags():
    result = runner.invoke(
        app, ["run", "tsp", "data.json", "qpu_1", "--local", "--classic-local"]
    )
    assert result.exit_code == 1
    assert "Please choose between '--local' and '--classic-local'." in result.output


def test_run_rejects_unimplemented_estimate_flag(tmp_path):
    f = tmp_path / "ds.json"
    f.write_text("{}", encoding="utf-8")
    result = runner.invoke(app, ["run", "tsp", str(f), "qpu_1", "--estimate"])
    assert result.exit_code == 1
    assert "--estimate" in result.output


def test_run_success_prints_artefacts(monkeypatch, tmp_path):
    ds_file = tmp_path / "graph.json"
    ds_file.write_text("{}", encoding="utf-8")

    fake_algo = SimpleNamespace(name="tsp:greedy:1.0", hash="algo_hash_1")
    fake_resource = SimpleNamespace(name="qpu_1")
    fake_constraint = {"qubits": 16}
    artefact_1 = SimpleNamespace(hash="art_hash_001")
    fake_output = SimpleNamespace(result=(SimpleNamespace(status="DONE"), [artefact_1]))

    fake_store, fake_runner = _make_engines(compatible=True)
    fake_runner.find_resource.return_value = (fake_resource, fake_constraint)
    fake_runner.resource_summary.return_value = [("Name:", "qpu_1")]
    fake_runner.select_algorithm.return_value = fake_algo
    fake_runner.run.return_value = fake_output

    fake_compat = [
        SimpleNamespace(
            name="tsp:greedy:1.0",
            status=True,
            constraints={"qubits": (4, 16, True)},
            algorithm=fake_algo,
        )
    ]

    monkeypatch.setattr(main_mod, "select_store_engine", lambda: fake_store)
    monkeypatch.setattr(main_mod, "select_runner_engine", lambda: fake_runner)
    monkeypatch.setattr(
        main_mod,
        "compatibility_checker",
        lambda problem, constraint, engine_type: fake_compat,
    )

    result = runner.invoke(app, ["run", "tsp", str(ds_file), "qpu_1", "--debug"])

    assert result.exit_code == 0
    assert "Workflow terminated run." in result.output
    assert "art_hash_001" in result.output
    fake_runner.run.assert_called_once()


def test_run_aborts_when_engines_missing_or_incompatible(monkeypatch, tmp_path):
    ds_file = tmp_path / "graph.json"
    ds_file.write_text("{}", encoding="utf-8")

    # Cas 1 : moteur manquant
    monkeypatch.setattr(main_mod, "select_store_engine", lambda: None)
    monkeypatch.setattr(main_mod, "select_runner_engine", lambda: None)
    res_missing = runner.invoke(app, ["run", "tsp", str(ds_file), "qpu_1"])
    assert res_missing.exit_code == 1
    assert "Engines not found" in res_missing.output

    # Cas 2 : moteurs incompatibles
    fake_store, fake_runner = _make_engines(compatible=False)
    monkeypatch.setattr(main_mod, "select_store_engine", lambda: fake_store)
    monkeypatch.setattr(main_mod, "select_runner_engine", lambda: fake_runner)
    res_incompat = runner.invoke(app, ["run", "tsp", str(ds_file), "qpu_1"])
    assert res_incompat.exit_code == 1
    assert "are not compatible" in " ".join(res_incompat.output.split())


def test_run_aborts_when_no_compatible_algorithm(monkeypatch, tmp_path):
    ds_file = tmp_path / "graph.json"
    ds_file.write_text("{}", encoding="utf-8")

    fake_store, fake_runner = _make_engines(compatible=True)
    fake_runner.find_resource.return_value = (SimpleNamespace(name="qpu_1"), {})
    fake_runner.select_algorithm.return_value = None

    monkeypatch.setattr(main_mod, "select_store_engine", lambda: fake_store)
    monkeypatch.setattr(main_mod, "select_runner_engine", lambda: fake_runner)
    monkeypatch.setattr(main_mod, "compatibility_checker", lambda *_: [])

    result = runner.invoke(app, ["run", "tsp", str(ds_file), "qpu_1"])
    assert result.exit_code == 1
    assert "No compatible algorithm found" in result.output


def test_init_command_success_and_error(monkeypatch, tmp_path):
    problem_dir = tmp_path / "problem"
    (problem_dir / "00_module").mkdir(parents=True)
    (problem_dir / "01-qaoa").mkdir(parents=True)

    mod_file = problem_dir / "00_module" / "mod.py"
    mod_file.write_text("# mod\n", encoding="utf-8")

    algo_file = problem_dir / "01-qaoa" / "algo.py"
    algo_file.write_text("# algo\n", encoding="utf-8")

    monkeypatch.setattr(main_mod, "files", lambda pkg: tmp_path)

    m_item = SimpleNamespace(name="mod_a", path=str(mod_file))
    a_item = SimpleNamespace(name="algo_a", path=str(algo_file))

    monkeypatch.setattr(main_mod, "load_modules", lambda path: [m_item])
    monkeypatch.setattr(main_mod, "load_algorithms", lambda path: [a_item])

    fake_store = MagicMock()
    fake_store.type = SimpleNamespace(value="qall")
    fake_store.add_module.return_value = "m_hash"
    fake_store.add_algorithm.return_value = "a_hash"
    fake_store.collect_constraints.return_value = {"min_qubits": 2}

    monkeypatch.setattr(main_mod, "select_store_engine", lambda: fake_store)
    monkeypatch.setattr(
        main_mod, "add_module", lambda item, h, constraints, stype: "mod_uuid"
    )
    monkeypatch.setattr(
        main_mod, "add_algorithm", lambda item, h, constraints, stype: "algo_uuid"
    )

    res_ok = runner.invoke(app, ["init"])
    assert res_ok.exit_code == 0
    assert "mod_a" in res_ok.output
    assert "algo_a" in res_ok.output

    # Simule une erreur lors du push vers le store -> init quitte avec code 1
    fake_store.add_module.side_effect = RuntimeError("registry down")
    res_err = runner.invoke(app, ["init"])
    assert res_err.exit_code == 1


def test_reset_command_with_and_without_yes(monkeypatch):
    cleared_mods = []
    cleared_algos = []
    monkeypatch.setattr(main_mod, "clear_module", lambda: cleared_mods.append(True))
    monkeypatch.setattr(main_mod, "clear_algorithm", lambda: cleared_algos.append(True))

    res_abort = runner.invoke(app, ["reset"], input="n\n")
    assert res_abort.exit_code != 0
    assert cleared_mods == []

    res_yes = runner.invoke(app, ["reset", "--yes"])
    assert res_yes.exit_code == 0
    assert "Local database reset." in res_yes.output
    assert cleared_mods == [True]
    assert cleared_algos == [True]
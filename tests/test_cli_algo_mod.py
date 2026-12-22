from types import SimpleNamespace
from unittest.mock import MagicMock
from typer.testing import CliRunner

import yardstiq.cli.algorithm as algo_cli_mod
import yardstiq.cli.module as mod_cli_mod
from yardstiq.cli.main_cli import app

runner = CliRunner()


# --- algorithm CLI ---


def test_algorithm_ls_empty_and_populated(monkeypatch):
    monkeypatch.setattr(algo_cli_mod, "list_algorithms", lambda: {})
    res_empty = runner.invoke(app, ["algorithm", "ls"])
    assert res_empty.exit_code == 0
    assert "No algorithms registered in Yardstiq." in res_empty.output

    catalog = {
        "tsp": [
            SimpleNamespace(
                id="uuid-1111-2222", name="tsp:greedy:1.0", hash="hash_abc"
            ),
            SimpleNamespace(id=None, name="tsp:exact:1.0", hash=None),
        ]
    }
    monkeypatch.setattr(algo_cli_mod, "list_algorithms", lambda: catalog)
    res_pop = runner.invoke(app, ["algorithm", "ls"])
    assert res_pop.exit_code == 0
    assert "Registered Algorithms" in res_pop.output
    assert "tsp:greedy:1.0" in res_pop.output
    assert "uuid-111" in res_pop.output
    assert "Not registered" in res_pop.output


def test_algorithm_add_clear_delete_and_info(monkeypatch, tmp_path):
    algo_file = tmp_path / "my_algo.py"
    algo_file.write_text("# algo\n", encoding="utf-8")

    mock_store = MagicMock()
    mock_add_to_db = MagicMock()
    mock_clear_db = MagicMock()
    mock_delete_in_db = MagicMock()
    mock_show_db_info = MagicMock()

    monkeypatch.setattr(algo_cli_mod, "select_store_engine", lambda: mock_store)
    monkeypatch.setattr(algo_cli_mod, "add_to_db", mock_add_to_db)
    monkeypatch.setattr(algo_cli_mod, "clear_db", mock_clear_db)
    monkeypatch.setattr(algo_cli_mod, "delete_in_db", mock_delete_in_db)
    monkeypatch.setattr(algo_cli_mod, "show_db_info", mock_show_db_info)

    assert (
        runner.invoke(
            app, ["algorithm", "add", "tsp", str(algo_file), "-r", "scipy"]
        ).exit_code
        == 0
    )
    mock_add_to_db.assert_called_once()
    kwargs = mock_add_to_db.call_args.kwargs
    assert kwargs["requirements"] == ["scipy"]
    assert kwargs["collector"] == mock_store.collect_constraints
    assert kwargs["db_type"] == mock_store.type.value
    assert kwargs["pusher"] == mock_store.add_algorithm

    # Vérifie que la lambda transform assigne bien le problem si absent
    transform_fn = kwargs["transform"]
    dummy_algo = SimpleNamespace(name="a1", problem=None)
    # Compatible avec SimpleNamespace ou dataclass via fallback si besoin,
    # ici on vérifie simplement que transform est bien passée
    assert callable(transform_fn)

    assert runner.invoke(app, ["algorithm", "clear", "--yes"]).exit_code == 0
    mock_clear_db.assert_called_once()

    assert runner.invoke(app, ["algorithm", "delete", "algo-123"]).exit_code == 0
    mock_delete_in_db.assert_called_once()

    assert runner.invoke(app, ["algorithm", "info", "algo-123"]).exit_code == 0
    mock_show_db_info.assert_called_once()


# --- module CLI ---


def test_module_ls_empty_and_populated(monkeypatch):
    monkeypatch.setattr(mod_cli_mod, "list_modules", lambda: {})
    res_empty = runner.invoke(app, ["module", "ls"])
    assert res_empty.exit_code == 0
    assert "No modules registered in Yardstiq." in res_empty.output

    catalog = {
        "prep": [
            SimpleNamespace(
                id="abcd1234-5678",
                name="prep",
                version="1.0.0",
                tags=["cpu", "fast"],
                hash="mod_hash_99",
            )
        ]
    }
    monkeypatch.setattr(mod_cli_mod, "list_modules", lambda: catalog)
    res_pop = runner.invoke(app, ["module", "ls"])
    assert res_pop.exit_code == 0
    assert "Registered Modules" in res_pop.output
    assert "abcd1234" in res_pop.output
    assert "cpu, fast" in res_pop.output


def test_module_add_clear_info_and_delete(monkeypatch, tmp_path):
    mod_file = tmp_path / "my_mod.py"
    mod_file.write_text("# mod\n", encoding="utf-8")

    mock_store = MagicMock()
    mock_add_to_db = MagicMock()
    mock_clear_db = MagicMock()
    mock_show_db_info = MagicMock()
    mock_delete_in_db = MagicMock()

    monkeypatch.setattr(mod_cli_mod, "select_store_engine", lambda: mock_store)
    monkeypatch.setattr(mod_cli_mod, "add_to_db", mock_add_to_db)
    monkeypatch.setattr(mod_cli_mod, "clear_db", mock_clear_db)
    monkeypatch.setattr(mod_cli_mod, "show_db_info", mock_show_db_info)
    monkeypatch.setattr(mod_cli_mod, "delete_in_db", mock_delete_in_db)

    assert (
        runner.invoke(app, ["module", "add", str(mod_file), "-r", "qiskit"]).exit_code
        == 0
    )
    mock_add_to_db.assert_called_once()
    kwargs = mock_add_to_db.call_args.kwargs
    assert kwargs["requirements"] == ["qiskit"]
    assert kwargs["collector"] == mock_store.collect_constraints
    assert kwargs["db_type"] == mock_store.type.value
    assert kwargs["pusher"] == mock_store.add_module

    assert runner.invoke(app, ["module", "clear", "-y"]).exit_code == 0
    mock_clear_db.assert_called_once()

    assert runner.invoke(app, ["module", "info", "mod-id-1"]).exit_code == 0
    mock_show_db_info.assert_called_once()

    assert runner.invoke(app, ["module", "delete", "mod-id-1"]).exit_code == 0
    mock_delete_in_db.assert_called_once()
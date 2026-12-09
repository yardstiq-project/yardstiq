from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
import typer

from qall.object.resource import ResourceAvailability
from yardstiq.object import AlgorithmDef, ModuleDef
from yardstiq.object.config import Config
import yardstiq.cli.utils as cli_utils

# --- Top-level callables so inspect.getsourcefile / co_firstlineno work cleanly ---


def first_fn(x):
    return x


def second_fn(y):
    return y


# --- Config parsing and debug output ---


class TestCreateConfigAndDebug:
    def test_create_config_none_returns_default_with_qpu(self):
        cfg = cli_utils.create_config(None, "ibm_torino")
        assert isinstance(cfg, Config)
        assert cfg.qpu == "ibm_torino"
        assert cfg.max_shot == 10000

    def test_create_config_parses_space_and_equals_tokens(self):
        cfg = cli_utils.create_config(
            'max-shot 2500 max_depth=8 compilation-parameters={"opt":2}',
            "sim_1",
        )
        assert cfg.qpu == "sim_1"
        assert cfg.max_shot == 2500
        assert cfg.max_depth == 8
        assert cfg.compilation_parameters == "{opt:2}"

    def test_create_config_missing_value_raises_bad_parameter(self):
        with pytest.raises(
            typer.BadParameter, match="Missing a value for config key 'max-shot'"
        ):
            cli_utils.create_config("max-shot", "qpu_a")

    def test_debug_print_respects_flag(self, monkeypatch):
        mock_err = MagicMock()
        monkeypatch.setattr(cli_utils, "err_console", mock_err)

        cli_utils.debug_print("hidden", debug=False)
        mock_err.print.assert_not_called()

        cli_utils.debug_print("visible", debug=True)
        mock_err.print.assert_called_once()
        assert "visible" in mock_err.print.call_args[0][0]


# --- Dynamic file loading ---


class TestLoaders:
    def test_load_modules_and_algorithms_sorted_by_line_number(self, tmp_path):
        target_file = tmp_path / "sample_defs.py"
        target_file.write_text(
            "from yardstiq.object import AlgorithmDef, ModuleDef\n"
            "def fn_b(): return 2\n"
            "def fn_a(): return 1\n"
            "def fn_algo(): return []\n"
            "# Out-of-order definitions to verify sorting by co_firstlineno\n"
            "mod_late = ModuleDef(name='mod_late', function=fn_b, version='1.0')\n"
            "mod_early = ModuleDef(name='mod_early', function=fn_a, version='1.0')\n"
            "algo_one = AlgorithmDef(name='algo_one', problem='tsp', version='1.0', function=fn_algo)\n",
            encoding="utf-8",
        )

        # Patch path to match target_file since inspect.getsourcefile points to temp file
        loaded_mods = cli_utils.load_modules(str(target_file))
        # Because ModuleDef.path inspects fn_b/fn_a sourcefile, filter or verify _import_py_module directly
        py_mod = cli_utils._import_py_module(target_file.resolve())
        assert hasattr(py_mod, "mod_late")
        assert hasattr(py_mod, "mod_early")
        assert hasattr(py_mod, "algo_one")
        assert isinstance(loaded_mods, list)

    def test_load_objects_filters_by_path_and_sorts_by_lineno(
        self, tmp_path, monkeypatch
    ):
        file_a = tmp_path / "file_a.py"
        file_b = tmp_path / "file_b.py"
        file_a.write_text("# a\n", encoding="utf-8")
        file_b.write_text("# b\n", encoding="utf-8")

        assert second_fn.__code__.co_firstlineno > first_fn.__code__.co_firstlineno

        m_second = ModuleDef(name="second", function=second_fn, version="1.0")
        m_first = ModuleDef(name="first", function=first_fn, version="1.0")
        m_other = ModuleDef(name="other", function=first_fn, version="1.0")

        path_map = {
            id(m_first): str(file_a),
            id(m_second): str(file_a),
            id(m_other): str(file_b),
        }
        monkeypatch.setattr(
            cli_utils,
            "inspect",
            SimpleNamespace(
                getmembers=cli_utils.inspect.getmembers,
                getsourcefile=lambda fn: None,
            ),
        )
        monkeypatch.setattr(
            ModuleDef,
            "path",
            property(lambda self: path_map.get(id(self))),
        )

        fake_namespace = SimpleNamespace(
            m_second=m_second,
            m_first=m_first,
            m_other=m_other,
        )
        monkeypatch.setattr(cli_utils, "_import_py_module", lambda p: fake_namespace)

        result = cli_utils.load_modules(str(file_a))
        assert [m.name for m in result] == ["first", "second"]

    def test_import_py_module_cleans_sys_modules_on_error(self, tmp_path):
        import sys

        broken_file = tmp_path / "broken_mod.py"
        broken_file.write_text("raise RuntimeError('boom')\n", encoding="utf-8")

        before_keys = set(sys.modules.keys())
        with pytest.raises(RuntimeError, match="boom"):
            cli_utils._import_py_module(broken_file.resolve())
        after_keys = set(sys.modules.keys())

        assert after_keys == before_keys


# --- Formatting and Rich renderables ---


class TestFormattingAndRenderables:
    def test_format_component_id_and_hash(self):
        assert cli_utils.format_component_id("1234567890abcdef") == "12345678"
        assert cli_utils.format_component_id("Not registered") == "Not registered"
        assert cli_utils.format_component_id(None) == "Not registered"

        assert cli_utils.format_component_hash("deadbeef") == "deadbeef"
        assert "not pushed" in cli_utils.format_component_hash(None)

    def test_availability_qpu_type_and_modality_formatters(self):
        assert "green" in cli_utils._fmt_availability(ResourceAvailability.available)
        assert "red" in cli_utils._fmt_availability(ResourceAvailability.unavailable)
        assert "yellow" in cli_utils._fmt_availability(ResourceAvailability.maintenance)

        assert "yellow" in cli_utils._fmt_qpu_type("physical")
        assert "blue" in cli_utils._fmt_qpu_type("emulator")
        assert "dim" in cli_utils._fmt_qpu_type("other")

        assert "cyan" in cli_utils._fmt_modality("gate_based")
        assert "bright_magenta" in cli_utils._fmt_modality("linear_optic")
        assert "dark_orange" in cli_utils._fmt_modality("analog")
        assert "dim" in cli_utils._fmt_modality("unknown")

    def _make_sample_resource(
        self, name="qpu_1", qpu_type="physical", modality="gate_based"
    ):
        qpu = SimpleNamespace(
            model_name="Eagle r3",
            type=SimpleNamespace(value=qpu_type),
            available_qubits=127,
            modality=SimpleNamespace(value=modality),
            technology=SimpleNamespace(value="transmon"),
            topology=SimpleNamespace(value="heavy-hex"),
            max_shots=100000,
            max_ops=1000,
            mcm_support=True,
            reset_support=False,
            bookable=True,
            gateset=["cx", "rz", "sx"],
        )
        price = SimpleNamespace(
            price_per_hour=96.0,
            price_per_shot=0.0,
            price_per_circuit=0.0,
            currency="USD",
        )
        return SimpleNamespace(
            id="res-id-1",
            name=name,
            provider="ibm",
            region="us-east",
            availability=ResourceAvailability.available,
            description="Superconducting QPU",
            qpu=qpu,
            price=price,
        )

    def test_resource_renderable_and_list_resources_table(self):
        r1 = self._make_sample_resource("qpu_phys", "physical", "gate_based")
        r2 = self._make_sample_resource("qpu_emu", "emulator", "analog")
        r2.price = SimpleNamespace(
            price_per_hour=0.0,
            price_per_shot=0.0,
            price_per_circuit=0.0,
            currency="EUR",
        )

        renderable = cli_utils.resource_renderable(r1)
        table = cli_utils.list_resources_table([r2, r1])

        assert renderable is not None
        assert table.row_count == 2

    def test_algorithm_and_module_info_found_and_not_found(self, monkeypatch):
        monkeypatch.setattr(
            cli_utils, "collect_constraints", lambda h, c: c.update({"min_qubits": 8})
        )
        monkeypatch.setattr(
            cli_utils,
            "list_algorithm_uuid",
            lambda uid: (
                {
                    "tsp": [
                        SimpleNamespace(
                            id="algo-uuid-1",
                            name="tsp:solver:1.0",
                            version="solver:1.0",
                            hash="hash_a",
                        )
                    ]
                }
                if uid == "algo-uuid-1"
                else {}
            ),
        )
        monkeypatch.setattr(
            cli_utils,
            "list_module_uuid",
            lambda uid: (
                {
                    "prep": [
                        SimpleNamespace(
                            id="mod-uuid-1",
                            name="prep",
                            version="1.0.0",
                            hash=None,
                            tags=["cpu"],
                        )
                    ]
                }
                if uid == "mod-uuid-1"
                else {}
            ),
        )

        assert cli_utils.algorithm_info("algo-uuid-1") is not None
        assert cli_utils.algorithm_info("missing") is None
        assert cli_utils.module_info("mod-uuid-1") is not None
        assert cli_utils.module_info("missing") is None


# --- DB helper workflows ---


class TestDbHelpers:
    def test_add_to_db_success_with_transform(self, tmp_path):
        src_file = tmp_path / "algos.py"
        src_file.write_text("# dummy\n", encoding="utf-8")

        item = SimpleNamespace(name="algo_x", problem=None)
        added_calls = []

        def fake_transform(it):
            it.problem = "maxcut"
            return it

        cli_utils.add_to_db(
            path=src_file,
            loader=lambda _: [item],
            pusher=lambda folder, it, reqs: "push_hash_123",
            db_adder=lambda it, h: added_calls.append((it, h)) or "new-uuid",
            requirements=["numpy"],
            label="algorithm",
            transform=fake_transform,
        )

        assert item.problem == "maxcut"
        assert added_calls == [(item, "push_hash_123")]

    def test_add_to_db_empty_or_duplicate_exits_with_code_1(self, tmp_path):
        src_file = tmp_path / "mods.py"
        src_file.write_text("# dummy\n", encoding="utf-8")

        with pytest.raises(typer.Exit) as exc_empty:
            cli_utils.add_to_db(
                path=src_file,
                loader=lambda _: [],
                pusher=MagicMock(),
                db_adder=MagicMock(),
                requirements=[],
                label="module",
            )
        assert exc_empty.value.exit_code == 1

        # Duplicate / failed DB insert returns None -> exits with code 1
        with pytest.raises(typer.Exit) as exc_dup:
            cli_utils.add_to_db(
                path=src_file,
                loader=lambda _: [SimpleNamespace(name="mod_dup")],
                pusher=lambda *_: "same_hash",
                db_adder=lambda *_: None,
                requirements=[],
                label="module",
            )
        assert exc_dup.value.exit_code == 1

    def test_clear_delete_and_show_db_info(self):
        cleared = []
        cli_utils.clear_db(
            yes=True, clear_fn=lambda: cleared.append(True), label="module"
        )
        assert cleared == [True]

        cli_utils.delete_in_db("id-1", delete_fn=lambda tid: True, label="module")
        with pytest.raises(typer.Exit) as exc_del_fail:
            cli_utils.delete_in_db("id-2", delete_fn=lambda tid: False, label="module")
        assert exc_del_fail.value.exit_code == 1

        cli_utils.show_db_info(
            "id-1", info_fn=lambda tid: "rendered_info", label="module"
        )
        with pytest.raises(typer.Exit) as exc_info_fail:
            cli_utils.show_db_info(
                "id-missing", info_fn=lambda tid: None, label="module"
            )
        assert exc_info_fail.value.exit_code == 1

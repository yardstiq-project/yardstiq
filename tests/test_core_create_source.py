import ast
from types import SimpleNamespace
import pytest

import yardstiq.core.create_source as cs

# --- Dummy functions defined at module level so inspect.getsource() can read them ---


def dummy_decorator(fn):
    return fn


def module(*args, **kwargs):
    """Dummy @module decorator for AST stripping tests."""
    if len(args) == 1 and callable(args[0]) and not kwargs:
        return args[0]
    return lambda fn: fn


@module
def sample_step_one(x):
    return x + 1


@dummy_decorator
@module(qubits=4)
def sample_step_two(x):
    return x * 2


def make_module(
    name="sample_step_one",
    func=sample_step_one,
    mod_hash=None,
    kwargs=None,
    qall_args=None,
):
    """Build a lightweight Module double compatible with create_source."""
    return SimpleNamespace(
        name=name,
        function=func,
        hash=mod_hash,
        kwargs=kwargs,
        qall_args=qall_args,
    )


# --- Unit tests for helper functions ---


class TestHelpers:
    def test_format_kwargs_empty_or_none(self):
        assert cs._format_kwargs(None) == ""
        assert cs._format_kwargs({}) == ""

    def test_format_kwargs_multiple_types(self):
        result = cs._format_kwargs({"qubits": 5, "backend": "qpu_a", "local": True})
        assert result == "qubits=5, backend='qpu_a', local=True"

    @pytest.mark.parametrize(
        "hash_val, expected",
        [
            (None, False),
            ("", False),
            ("Not registered", False),
            ("abc123def", True),
        ],
    )
    def test_is_module_registered(self, hash_val, expected):
        mod = make_module(mod_hash=hash_val)
        assert cs._is_module_registered(mod) is expected


# --- Unit tests for AST decorator removal ---


class TestRemoveModuleDecorator:
    @pytest.mark.parametrize(
        "decorator_line",
        [
            "@module",
            "@ys.module",
            "@module()",
            "@module(tags=['qaoa'])",
            "@pkg.sub.module(version='1.0')",
        ],
    )
    def test_strips_all_module_decorator_variants(self, decorator_line):
        raw_code = f"""
        {decorator_line}
        def compute(data):
            return data
        """
        cleaned = cs.remove_module_decorator(raw_code)
        assert "module" not in cleaned
        assert "def compute(data):" in cleaned

    def test_preserves_non_module_decorators_and_supports_async(self):
        raw_code = """
        @other_decorator
        @ys.module(qubits=2)
        @custom.wrap(timeout=10)
        async def async_compute(x):
            return x
        """
        cleaned = cs.remove_module_decorator(raw_code)
        assert "@other_decorator" in cleaned
        assert "@custom.wrap(timeout=10)" in cleaned
        assert "module" not in cleaned
        assert "async def async_compute(x):" in cleaned

    def test_handles_source_without_function_def(self):
        cleaned = cs.remove_module_decorator("CONSTANT = 42\n")
        assert cleaned.strip() == "CONSTANT = 42"


# --- Unit tests for code generation ---


class TestCodeGeneration:
    def test_create_task_standard_and_entrypoint(self):
        m1 = make_module(
            name="sample_step_one",
            func=sample_step_one,
            kwargs={"retries": 2},
        )
        m2 = make_module(
            name="sample_step_two",
            func=sample_step_two,
            kwargs=None,
        )

        code = cs.create_task([m1, m2], entrypoint=False)
        assert "@qall.task(retries=2)\ndef sample_step_one(x):" in code
        assert "@qall.task()\n@dummy_decorator\ndef sample_step_two(x):" in code
        assert "@module" not in code
        assert code.endswith("\n\n")
        ast.parse(code)

        entry_code = cs.create_task([m1], entrypoint=True)
        assert "@qall.task(entrypoint=True, retries=2)" in entry_code
        ast.parse(entry_code)

    def test_create_workflow_mixed_registered_and_unregistered(self):
        registered = make_module(name="mod_reg", mod_hash="hash_001")
        unregistered = make_module(name="mod_local", mod_hash="Not registered")

        code = cs.create_workflow([registered, unregistered], args={"name": "wf_test"})

        expected_lines = [
            "@workflow(name='wf_test')",
            "def dynamique_source(config=None):",
            "    res = None",
            "    res = qall.run('hash_001', res)",
            "    res = mod_local(res)",
        ]
        assert code == "\n".join(expected_lines) + "\n"
        ast.parse(code)

    def test_create_source_all_registered_omits_task_block(self):
        m1 = make_module(name="reg_1", mod_hash="h_111")
        m2 = make_module(name="reg_2", mod_hash="h_222")

        code = cs.create_source([m1, m2], args={"timeout": 60})

        assert "@qall.task" not in code
        assert code.startswith("@qall.workflow(timeout=60)\n")
        assert "    res = config\n" in code
        assert "    res = qall.run('h_111', res)\n" in code
        assert "    res = qall.run('h_222', res)\n" in code
        assert code.endswith("    return (res, config)\n")
        ast.parse(code)

    def test_create_source_mixed_modules_prioritizes_qall_args(self):
        unreg = make_module(
            name="sample_step_one",
            func=sample_step_one,
            mod_hash=None,
            qall_args={"cpus": 4},
            kwargs={"cpus": 1},
        )
        unreg_fallback = make_module(
            name="sample_step_two",
            func=sample_step_two,
            mod_hash="",
            qall_args=None,
            kwargs={"memory": "2GB"},
        )
        reg = make_module(name="remote_step", mod_hash="hash_999")

        code = cs.create_source([unreg, reg, unreg_fallback])

        assert "@qall.task(cpus=4)\ndef sample_step_one(x):" in code
        assert (
            "@qall.task(memory='2GB')\n@dummy_decorator\ndef sample_step_two(x):"
            in code
        )
        assert "\n\n\n@qall.workflow()\ndef source(config):" in code
        assert "    res = sample_step_one(res)" in code
        assert "    res = qall.run('hash_999', res)" in code
        assert "    res = sample_step_two(res)" in code
        assert "    return (res, config)" in code
        ast.parse(code)

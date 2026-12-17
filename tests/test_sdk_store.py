import pytest

from yardstiq.object import Module
import yardstiq.sdk.store as store_mod
from yardstiq.sdk.store import Store


@pytest.fixture
def sample_registry(monkeypatch):
    """Populate a deterministic in-memory module dictionary for Store lookups."""
    m_single = Module(
        name="prep",
        version="1.0.0",
        tags=["cpu", "init"],
        id="id-1",
        hash="h-1",
        constraints={},
        storage="qall",
    )
    m_v1 = Module(
        name="ansatz",
        version="1.0.0",
        tags=["qpu", "qaoa"],
        id="id-2",
        hash="h-2",
        constraints={},
        storage="qall",
    )
    m_v2 = Module(
        name="ansatz",
        version="1.0.1",
        tags=["qpu", "qaoa", "optimized"],
        id="id-3",
        hash="h-3",
        constraints={},
        storage="qall",
    )

    catalog = {
        "prep": [m_single],
        "ansatz": [m_v1, m_v2],
    }
    monkeypatch.setattr(store_mod, "list_modules", lambda: catalog)
    return {"prep": m_single, "ansatz_v1": m_v1, "ansatz_v2": m_v2}


class TestStoreInstantiationAndGetItem:
    def test_store_cannot_be_instantiated(self):
        with pytest.raises(TypeError, match="Store cannot be instantiated"):
            Store()

    def test_getitem_single_version_by_name(self, sample_registry):
        assert Store["prep"] == sample_registry["prep"]

    def test_getitem_missing_module_raises_key_error(self, sample_registry):
        with pytest.raises(KeyError, match="Can't find module 'unknown' in store"):
            _ = Store["unknown"]

    def test_getitem_ambiguous_multiple_versions_raises_key_error(
        self, sample_registry
    ):
        with pytest.raises(
            KeyError,
            match=r"Multiple versions found for 'ansatz' \(1\.0\.0, 1\.0\.1\)",
        ):
            _ = Store["ansatz"]

    def test_getitem_tuple_with_positive_and_negative_index(self, sample_registry):
        assert Store["ansatz", 0] == sample_registry["ansatz_v1"]
        assert Store["ansatz", 1] == sample_registry["ansatz_v2"]
        assert Store["ansatz", -1] == sample_registry["ansatz_v2"]

    def test_getitem_tuple_out_of_bounds_index_raises_key_error(self, sample_registry):
        with pytest.raises(KeyError, match="Index 5 out of bounds for 'ansatz'"):
            _ = Store["ansatz", 5]

    def test_getitem_tuple_with_exact_version_string(self, sample_registry):
        assert Store["ansatz", "1.0.1"] == sample_registry["ansatz_v2"]

    def test_getitem_tuple_with_missing_version_raises_key_error(self, sample_registry):
        with pytest.raises(
            KeyError,
            match="Missing module 'ansatz' with version '9.9.9'",
        ):
            _ = Store["ansatz", "9.9.9"]

    def test_getitem_tuple_with_missing_module_name_raises_key_error(
        self, sample_registry
    ):
        with pytest.raises(KeyError, match="Can't find module 'ghost' in store"):
            _ = Store["ghost", 0]

    @pytest.mark.parametrize(
        "invalid_key",
        [
            123,
            True,
            ("ansatz",),
            ("ansatz", "1.0.0", "extra"),
            ("ansatz", 1.5),
            ("ansatz", None),
            (
                "ansatz",
                True,
            ),  # Boolean selector must be rejected despite bool subclassing int
            (
                "ansatz",
                False,
            ),  # Boolean selector must be rejected despite bool subclassing int
        ],
    )
    def test_getitem_unsupported_key_format_raises_key_error(
        self, sample_registry, invalid_key
    ):
        with pytest.raises(KeyError, match="Unsupported usage of the store"):
            _ = Store[invalid_key]  # type: ignore[index]


class TestStoreGetAttr:
    def test_getattr_resolves_unique_module(self, sample_registry):
        assert Store.prep == sample_registry["prep"]

    def test_getattr_converts_missing_or_ambiguous_key_error_to_attribute_error(
        self, sample_registry
    ):
        with pytest.raises(AttributeError, match="Can't find module 'missing'"):
            _ = Store.missing

        with pytest.raises(
            AttributeError, match="Multiple versions found for 'ansatz'"
        ):
            _ = Store.ansatz


class TestStoreList:
    def test_list_without_name_raises_error(self, sample_registry):
        with pytest.raises(TypeError):
            Store.list()  # type: ignore[call-arg]
        with pytest.raises(KeyError, match="Bad usage of list"):
            Store.list(None)  # type: ignore[arg-type]

    def test_list_filtered_by_name(self, sample_registry):
        assert Store.list(name="ansatz") == [
            sample_registry["ansatz_v1"],
            sample_registry["ansatz_v2"],
        ]
        assert Store.list(name="nonexistent") == []

    def test_list_filtered_by_version(self, sample_registry):
        assert Store.list("ansatz", version="1.0.0") == [
            sample_registry["ansatz_v1"],
        ]
        assert Store.list("ansatz", version="9.9.9") == []

    def test_list_filtered_by_tags_subset(self, sample_registry):
        assert Store.list("ansatz", tags=["qpu"]) == [
            sample_registry["ansatz_v1"],
            sample_registry["ansatz_v2"],
        ]
        assert Store.list("ansatz", tags=["qpu", "optimized"]) == [
            sample_registry["ansatz_v2"],
        ]
        assert len(Store.list("ansatz", tags=[])) == 2
        assert Store.list("ansatz", tags=["gpu"]) == []

    def test_list_combined_name_version_and_tags_filters(self, sample_registry):
        assert Store.list(name="ansatz", version="1.0.0", tags=["qaoa"]) == [
            sample_registry["ansatz_v1"]
        ]
        assert Store.list(name="ansatz", version="1.0.0", tags=["optimized"]) == []

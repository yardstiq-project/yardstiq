from yardstiq.runner import QallRunner
from yardstiq.store import QallStore

import yardstiq.core.engine_selector as es


def test_select_store_and_runner_engines_return_defaults():
    assert es.DEFAULT_STORE is QallStore
    assert es.DEFAULT_RUNNER is QallRunner
    assert es.select_store_engine() is QallStore
    assert es.select_runner_engine() is QallRunner


def test_select_engines_reflect_overridden_defaults(monkeypatch):
    monkeypatch.setattr(es, "DEFAULT_STORE", None)
    monkeypatch.setattr(es, "DEFAULT_RUNNER", None)
    assert es.select_store_engine() is None
    assert es.select_runner_engine() is None
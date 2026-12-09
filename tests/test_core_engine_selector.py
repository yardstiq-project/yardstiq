from yardstiq.engine import Qall

import yardstiq.core.engine_selector as es


def test_select_engine_returns_default_qall():
    assert es.DEFAULT is Qall
    assert es.select_engine() is Qall


def test_select_engine_reflects_overridden_default(monkeypatch):
    monkeypatch.setattr(es, "DEFAULT", None)
    assert es.select_engine() is None

from types import SimpleNamespace
from unittest.mock import MagicMock

import yardstiq.core.create_workflow as cw


def test_create_workflow_info_defaults(monkeypatch):
    mock_wf_cls = MagicMock(
        side_effect=lambda i, c, l, cl: SimpleNamespace(
            instance=i, config=c, local=l, classic_local=cl
        )
    )
    monkeypatch.setattr(cw, "WorkflowInfo", mock_wf_cls)

    dummy_instance = SimpleNamespace(dataset="ds_1")
    dummy_config = SimpleNamespace(qpu="qpu_1")

    result = cw.create_workflow_info(dummy_instance, dummy_config)

    mock_wf_cls.assert_called_once_with(dummy_instance, dummy_config, False, False)
    assert result.instance is dummy_instance
    assert result.config is dummy_config
    assert result.local is False
    assert result.classic_local is False


def test_create_workflow_info_custom_flags(monkeypatch):
    mock_wf_cls = MagicMock(return_value="workflow_info_obj")
    monkeypatch.setattr(cw, "WorkflowInfo", mock_wf_cls)

    dummy_instance = object()
    dummy_config = object()

    result = cw.create_workflow_info(
        dummy_instance,
        dummy_config,
        local=True,
        classic_local=True,
    )

    mock_wf_cls.assert_called_once_with(dummy_instance, dummy_config, True, True)
    assert result == "workflow_info_obj"

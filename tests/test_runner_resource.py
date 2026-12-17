from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

# Ajuste en `yardstiq.runner.resource` / `yardstiq.runner.qall_runner` selon ton arborescence
import yardstiq.runner.qall.resource as res_mod
import yardstiq.runner.qall.qall_runner as qr_mod
from yardstiq.runner.qall.qall_runner import QallRunner


class TestLogToProvider:
    @pytest.mark.parametrize(
        "provider_name, creds",
        [
            (None, SimpleNamespace(credentials={"token": "abc"})),
            ("scaleway", None),
            (None, None),
        ],
    )
    def test_returns_none_when_name_or_credentials_missing(
        self, monkeypatch, provider_name, creds
    ):
        monkeypatch.setattr(res_mod, "get_logged_provider_name", lambda: provider_name)
        monkeypatch.setattr(res_mod, "get_provider_login_credentials", lambda: creds)
        mock_get_client = MagicMock()
        monkeypatch.setattr(res_mod, "get_provider_client_by_name", mock_get_client)

        assert res_mod.log_to_provider() is None
        mock_get_client.assert_not_called()

    def test_logs_in_and_returns_provider_client(self, monkeypatch):
        mock_provider = MagicMock()
        raw_credentials = {"api_key": "xyz_123"}

        monkeypatch.setattr(res_mod, "get_logged_provider_name", lambda: "ovh")
        monkeypatch.setattr(
            res_mod,
            "get_provider_login_credentials",
            lambda: SimpleNamespace(credentials=raw_credentials),
        )
        mock_get_client = MagicMock(return_value=mock_provider)
        monkeypatch.setattr(res_mod, "get_provider_client_by_name", mock_get_client)

        client = res_mod.log_to_provider()

        mock_get_client.assert_called_once_with("ovh")
        mock_provider.login.assert_called_once_with(raw_credentials)
        assert client is mock_provider


class TestQallRunnerListProviderResources:
    def test_local_mode_uses_local_resources_client(self, monkeypatch):
        expected_resources = [SimpleNamespace(name="local_sim")]
        mock_local_client = MagicMock()
        mock_local_client.list_quantum_resources.return_value = expected_resources
        monkeypatch.setattr(qr_mod, "LOCAL_RESOURCES", mock_local_client)

        mock_log = MagicMock()
        monkeypatch.setattr(qr_mod, "log_to_provider", mock_log)

        result = QallRunner.list_provider_resources(local=True)

        assert result == expected_resources
        mock_local_client.list_quantum_resources.assert_called_once_with()
        mock_log.assert_not_called()

    def test_remote_mode_returns_none_when_not_logged_in(self, monkeypatch):
        monkeypatch.setattr(qr_mod, "log_to_provider", lambda: None)

        assert QallRunner.list_provider_resources(local=False) is None

    def test_remote_mode_returns_provider_quantum_resources(self, monkeypatch):
        expected_resources = [SimpleNamespace(name="remote_qpu_1")]
        mock_provider = MagicMock()
        mock_provider.list_quantum_resources.return_value = expected_resources
        monkeypatch.setattr(qr_mod, "log_to_provider", lambda: mock_provider)

        result = QallRunner.list_provider_resources(local=False)

        assert result == expected_resources
        mock_provider.list_quantum_resources.assert_called_once_with()
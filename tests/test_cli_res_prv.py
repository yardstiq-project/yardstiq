from types import SimpleNamespace
from unittest.mock import MagicMock
from typer.testing import CliRunner

import yardstiq.cli.provider as prov_cli_mod
import yardstiq.cli.resource as res_cli_mod
from yardstiq.cli.main_cli import app
from yardstiq.cli.provider import parse_extra_args

runner = CliRunner()


# --- parse_extra_args ---


def test_parse_extra_args_formats():
    args = [
        "--project-id=proj_123",
        "--secret-key",
        "sec_456",
        "--enable-cache",
        "--next-flag=ok",
    ]
    parsed = parse_extra_args(args)
    assert parsed == {
        "project_id": "proj_123",
        "secret_key": "sec_456",
        "enable_cache": "true",
        "next_flag": "ok",
    }


# --- provider CLI ---


def test_provider_login_with_extra_args_and_registry(monkeypatch):
    mock_client = MagicMock()
    mock_client.get_credential_fields.return_value = []
    monkeypatch.setattr(
        prov_cli_mod.qall.core, "get_provider_client_by_name", lambda name: mock_client
    )

    mock_runner = MagicMock()
    mock_runner.login.return_value = True
    monkeypatch.setattr(prov_cli_mod, "select_runner_engine", lambda: mock_runner)

    mock_login_reg = MagicMock()
    monkeypatch.setattr(prov_cli_mod.qall.core, "login_registry", mock_login_reg)

    result = runner.invoke(
        app,
        [
            "provider",
            "login",
            "scaleway",
            "--registry",
            "https://reg.example.com",
            "--api-key=tok_123",
        ],
    )

    assert result.exit_code == 0
    assert "Successfully authenticated on scaleway." in result.output
    assert "Successfully authenticated on https://reg.example.com." in result.output
    mock_runner.login.assert_called_once_with("scaleway", credentials={"api_key": "tok_123"})
    mock_login_reg.assert_called_once_with(
        registry_domain="https://reg.example.com",
        credentials={"api_key": "tok_123"},
    )


def test_provider_login_prompts_for_missing_fields(monkeypatch):
    mock_client = MagicMock()
    mock_client.get_credential_fields.return_value = [
        {"name": "token", "prompt": "Enter token", "hide_input": True}
    ]
    monkeypatch.setattr(
        prov_cli_mod.qall.core, "get_provider_client_by_name", lambda name: mock_client
    )

    mock_runner = MagicMock()
    mock_runner.login.side_effect = lambda name, credentials: credentials.get("token") == "secret"
    monkeypatch.setattr(prov_cli_mod, "select_runner_engine", lambda: mock_runner)

    result = runner.invoke(app, ["provider", "login", "ibm"], input="secret\n")
    assert result.exit_code == 0
    assert "Successfully authenticated on ibm." in result.output


def test_provider_logout_logged_in_and_already_out(monkeypatch):
    mock_runner = MagicMock()
    monkeypatch.setattr(prov_cli_mod, "select_runner_engine", lambda: mock_runner)

    mock_runner.logout.return_value = "scaleway"
    res_out = runner.invoke(app, ["provider", "logout"])
    assert res_out.exit_code == 0
    assert "Dropped provider credentials successfully from scaleway." in res_out.output

    mock_runner.logout.return_value = ""
    res_already = runner.invoke(app, ["provider", "logout"])
    assert res_already.exit_code == 0
    assert "Already logged out." in res_already.output


# --- resource CLI ---


def test_resource_ls_error_and_success(monkeypatch):
    mock_runner = MagicMock()
    monkeypatch.setattr(res_cli_mod, "select_runner_engine", lambda: mock_runner)

    # Non connecté -> exit code 1
    mock_runner.list_provider_resources.return_value = None
    assert runner.invoke(app, ["resource", "ls"]).exit_code == 1

    # Liste vide -> exit code 1
    mock_runner.list_provider_resources.return_value = []
    assert runner.invoke(app, ["resource", "ls", "--local"]).exit_code == 1

    # Liste valide -> exit code 0
    fake_res = [SimpleNamespace(name="local_qpu")]
    mock_runner.list_provider_resources.return_value = fake_res
    mock_runner.list_resource_info.return_value = fake_res
    monkeypatch.setattr(
        res_cli_mod, "list_resources_table", lambda lst: "RESOURCES_TABLE"
    )

    res_ok = runner.invoke(app, ["resource", "ls", "-l"])
    assert res_ok.exit_code == 0
    assert "RESOURCES_TABLE" in res_ok.output
    mock_runner.list_resource_info.assert_called_once_with(fake_res)


def test_resource_info_found_and_not_found(monkeypatch):
    fake_res = SimpleNamespace(name="qpu_target")
    mock_runner = MagicMock()
    mock_runner.list_provider_resources.return_value = [fake_res]
    mock_runner.resource_info.side_effect = lambda r: SimpleNamespace(name=r.name)

    monkeypatch.setattr(res_cli_mod, "select_runner_engine", lambda: mock_runner)
    monkeypatch.setattr(
        res_cli_mod, "resource_renderable", lambda info: f"DETAILS:{info.name}"
    )

    res_ok = runner.invoke(app, ["resource", "info", "qpu_target", "--local"])
    assert res_ok.exit_code == 0
    assert "DETAILS:qpu_target" in res_ok.output
    mock_runner.resource_info.assert_called_once_with(fake_res)

    res_missing = runner.invoke(app, ["resource", "info", "qpu_missing", "--local"])
    assert res_missing.exit_code == 1
    assert "No resources found with name : qpu_missing." in res_missing.output
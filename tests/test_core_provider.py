from unittest.mock import MagicMock

import yardstiq.core.provider as prv


def test_login_provider_ys_forwards_kwargs_as_dict(monkeypatch):
    mock_login = MagicMock(return_value=True)
    monkeypatch.setattr(prv, "login_provider", mock_login)

    status = prv.login_provider_ys("scaleway", token="secret_tok", project_id="prj_1")

    mock_login.assert_called_once_with(
        "scaleway",
        {"token": "secret_tok", "project_id": "prj_1"},
    )
    assert status is True


def test_login_provider_ys_without_extra_kwargs(monkeypatch):
    mock_login = MagicMock(return_value=False)
    monkeypatch.setattr(prv, "login_provider", mock_login)

    status = prv.login_provider_ys("ibm")

    mock_login.assert_called_once_with("ibm", {})
    assert status is False


def test_logout_provider_ys(monkeypatch):
    mock_logout = MagicMock(return_value="Logged out successfully")
    monkeypatch.setattr(prv, "logout_provider", mock_logout)

    msg = prv.logout_provider_ys()

    mock_logout.assert_called_once_with()
    assert msg == "Logged out successfully"

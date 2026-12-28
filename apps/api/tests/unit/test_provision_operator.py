import getpass
import warnings

import pytest

from watchtower import provision_operator as command
from watchtower.security.passwords import verify_password


class FakeRepository:
    def __init__(self):
        self.created = None
        self.reset = None

    def create_user(self, username, password_hash):
        self.created = (username, password_hash)
        return 17

    def reset_password(self, username, password_hash):
        self.reset = (username, password_hash)
        return True


def test_provisions_fixed_operator_from_confirmed_hidden_password(monkeypatch):
    password = "synthetic-operator-π-password"
    responses = iter((password, password))
    prompts = []
    repository = FakeRepository()
    monkeypatch.setattr(
        command.getpass,
        "getpass",
        lambda prompt: prompts.append(prompt) or next(responses),
    )

    user_id = command.provision_operator(repository)

    assert user_id == 17
    assert prompts == ["Operator password: ", "Confirm operator password: "]
    assert repository.created[0] == "operator"
    assert repository.created[1] != password
    assert verify_password(password, repository.created[1])


def test_rejects_empty_password_without_provisioning(monkeypatch):
    responses = iter(("", ""))
    repository = FakeRepository()
    monkeypatch.setattr(command.getpass, "getpass", lambda _: next(responses))

    with pytest.raises(ValueError, match="must not be empty"):
        command.provision_operator(repository)

    assert repository.created is None


def test_rejects_password_confirmation_mismatch(monkeypatch):
    responses = iter(("synthetic-password-one", "synthetic-password-two"))
    repository = FakeRepository()
    monkeypatch.setattr(command.getpass, "getpass", lambda _: next(responses))

    with pytest.raises(ValueError, match="do not match"):
        command.provision_operator(repository)

    assert repository.created is None


def test_rejects_password_input_fallback_that_could_echo(monkeypatch):
    repository = FakeRepository()
    calls = 0

    def prompt(_):
        nonlocal calls
        calls += 1
        warnings.warn("echo would be enabled", getpass.GetPassWarning)
        return "synthetic-password"

    monkeypatch.setattr(command.getpass, "getpass", prompt)

    with pytest.raises(getpass.GetPassWarning):
        command.provision_operator(repository)

    assert calls == 1
    assert repository.created is None


def test_command_does_not_accept_password_arguments(capsys, monkeypatch):
    monkeypatch.setattr(command.getpass, "getpass", lambda _: pytest.fail("must not prompt"))

    assert command.main(["synthetic-password-argument"]) == 2
    captured = capsys.readouterr()
    assert "synthetic-password-argument" not in captured.out + captured.err


def test_reset_command_uses_confirmed_hidden_password(capsys, monkeypatch):
    password = "synthetic-reset-password"
    repository = FakeRepository()
    responses = iter((password, password))
    monkeypatch.setattr(command.getpass, "getpass", lambda _: next(responses))
    monkeypatch.setattr(command, "SqlAuthRepository", lambda _: repository)

    assert command.main(["--reset"]) == 0
    assert repository.created is None
    assert repository.reset[0] == "operator"
    assert verify_password(password, repository.reset[1])
    assert password not in capsys.readouterr().out

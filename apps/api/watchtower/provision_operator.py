import getpass
import hmac
import sys
import warnings
from typing import Sequence

from sqlalchemy.exc import SQLAlchemyError

from watchtower.config import OPERATOR_USERNAME
from watchtower.repositories.auth import SqlAuthRepository
from watchtower.security.passwords import MAX_PASSWORD_LENGTH, hash_password


def _prompt_password_hash() -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Operator password: ")
        confirmation = getpass.getpass("Confirm operator password: ")

    if not password:
        raise ValueError("Password must not be empty.")
    if not 15 <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be between 15 and {MAX_PASSWORD_LENGTH} characters.")
    if not hmac.compare_digest(
        password.encode("utf-8"), confirmation.encode("utf-8")
    ):
        raise ValueError("Passwords do not match.")

    return hash_password(password)


def provision_operator(repository: SqlAuthRepository) -> int:
    return repository.create_user(OPERATOR_USERNAME, _prompt_password_hash())


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments not in ([], ["--reset"]):
        print(
            "Usage: python -m watchtower.provision_operator [--reset]. Enter passwords at the prompt.",
            file=sys.stderr,
        )
        return 2

    try:
        from watchtower.database import engine

        repository = SqlAuthRepository(engine)
        if arguments:
            if not repository.reset_password(OPERATOR_USERNAME, _prompt_password_hash()):
                print("No operator account exists. Run provisioning without --reset.", file=sys.stderr)
                return 1
        else:
            provision_operator(repository)
    except getpass.GetPassWarning:
        print("A terminal with hidden password input is required.", file=sys.stderr)
        return 1
    except EOFError:
        print("Password input was not completed.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print(
            "Could not update the operator account; verify database access and whether it is already provisioned.",
            file=sys.stderr,
        )
        return 1

    print("Operator password reset; previous sessions revoked." if arguments else "Operator account provisioned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import getpass
import hmac
import sys
import warnings
from typing import Sequence

from sqlalchemy.exc import SQLAlchemyError

from watchtower.repositories.auth import SqlAuthRepository
from watchtower.security.passwords import hash_password


OPERATOR_USERNAME = "operator"


def provision_operator(repository: SqlAuthRepository) -> int:
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Operator password: ")
        confirmation = getpass.getpass("Confirm operator password: ")

    if not password:
        raise ValueError("Password must not be empty.")
    if not hmac.compare_digest(
        password.encode("utf-8"), confirmation.encode("utf-8")
    ):
        raise ValueError("Passwords do not match.")

    password_hash = hash_password(password)
    del password, confirmation
    return repository.create_user(OPERATOR_USERNAME, password_hash)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments:
        print(
            "This command accepts no arguments; enter the password at the prompt.",
            file=sys.stderr,
        )
        return 2

    try:
        from watchtower.database import engine

        user_id = provision_operator(SqlAuthRepository(engine))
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
            "Could not provision the operator account; verify database access "
            "and that it is not already provisioned.",
            file=sys.stderr,
        )
        return 1

    print("Operator account provisioned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

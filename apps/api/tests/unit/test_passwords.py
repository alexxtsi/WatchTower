from watchtower.security.passwords import hash_password, verify_password


TEST_PASSWORD = "synthetic-watchtower-operator-password"


def test_correct_password_verifies():
    password_hash = hash_password(TEST_PASSWORD)

    assert password_hash.startswith("$argon2id$")
    assert verify_password(TEST_PASSWORD, password_hash)


def test_different_password_is_rejected():
    password_hash = hash_password(TEST_PASSWORD)

    assert not verify_password("different-synthetic-password", password_hash)


def test_same_password_produces_distinct_verifiable_hashes():
    first_hash = hash_password(TEST_PASSWORD)
    second_hash = hash_password(TEST_PASSWORD)

    assert first_hash != second_hash
    assert verify_password(TEST_PASSWORD, first_hash)
    assert verify_password(TEST_PASSWORD, second_hash)

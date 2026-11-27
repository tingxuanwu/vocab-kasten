"""Scenario 5: the data is in Postgres, not in the image's default SQLite file."""

import stack as st


def test_a_created_entry_is_in_the_postgres_table(make_entry):
    entry = make_entry(term="das Eichhörnchen")

    output = st.compose_ok(
        "exec", "-T", "db",
        "psql", "-U", st.POSTGRES_USER, "-d", st.POSTGRES_DB, "-tA",
        "-c", f"select term from vocabulary_entries where id = {int(entry['id'])}",
    )  # fmt: skip

    assert output.strip() == "das Eichhörnchen"


def test_the_image_default_sqlite_file_is_not_used(stack):
    result = st.compose("exec", "-T", "app", "test", "-e", "/data/vocabkasten.db")

    assert result.returncode == 1, result.stdout + result.stderr

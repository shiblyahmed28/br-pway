from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from core.accounts.models import User

pytestmark = pytest.mark.django_db


def run(*args):
    out = StringIO()
    call_command("create_super_admin", *args, stdout=out)
    return out.getvalue()


def test_bootstraps_on_an_empty_database_and_names_the_next_step():
    assert User.objects.count() == 0
    output = run("--email", "Chief@Example.test", "--username", "Chief", "--name", "Chief Admin")
    user = User.objects.get()
    assert (user.username, user.email, user.is_super_admin, user.is_active) == (
        "chief", "chief@example.test", True, True,
    )  # fmt: skip
    assert "set_login_password --username chief" in output


def test_email_and_username_are_required():
    with pytest.raises(CommandError):
        call_command("create_super_admin", "--username", "chief")
    with pytest.raises(CommandError):
        call_command("create_super_admin", "--email", "a@example.test")


def test_existing_username_or_bad_input_is_a_clean_error():
    run("--email", "a@example.test", "--username", "chief")
    with pytest.raises(CommandError, match="already used"):
        run("--email", "other@example.test", "--username", "chief")
    with pytest.raises(CommandError, match="e-mail"):
        run("--email", "nope", "--username", "someone")
    assert User.objects.count() == 1

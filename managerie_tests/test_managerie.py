import argparse
import io
import json
import re
import warnings
from html import unescape

import pytest
from django import forms
from django.utils.crypto import get_random_string

from django_managerie.forms import ArgumentParserForm


@pytest.mark.django_db
def test_managerie(admin_client):
    assert "Commands" in admin_client.get("/admin/").content.decode()
    csup_content = admin_client.get("/admin/managerie/auth/createsuperuser/").content.decode()
    assert "Used to create a superuser." in csup_content
    assert "Verbosity" in csup_content
    assert "Username" in csup_content
    assert "Database" in csup_content
    all_commands_content = admin_client.get("/admin/managerie/").content.decode()
    assert "Mg Test Command" in all_commands_content
    assert "mg_test_command" in all_commands_content
    assert "Mg Disabled Command" not in all_commands_content
    assert "mg_disabled_command" not in all_commands_content


@pytest.mark.django_db
def test_mg_test_command(admin_client, admin_user):
    url = "/admin/managerie/managerie_test_app/mg_test_command/"
    resp = admin_client.get(url).content.decode()
    assert "wololo" in resp
    assert "multipart/form-data" not in resp
    string = get_random_string(42)
    content = admin_client.post(
        url,
        {
            "true_option": "1",
            "false_option": "1",
            "string_option": string,
        },
    ).content.decode()
    assert "Command executed successfully." in content
    data = json.loads(unescape(content[content.index("XXX:") + 4 : content.index(":XXX")]))
    assert data["string_option"] == string
    assert admin_user.username
    assert data["username"] == admin_user.username


@pytest.mark.django_db
def test_mg_stdin_command_text(admin_client):
    url = "/admin/managerie/managerie_test_app/mg_stdin_command/"
    content = admin_client.post(
        url,
        {
            "operation": "uppercase",
            "_managerie_stdin_content": "let us scream",
        },
    ).content.decode()
    assert "Command executed successfully." in content
    assert "LET US SCREAM" in content


@pytest.mark.django_db
def test_mg_stdin_command_file(admin_client):
    url = "/admin/managerie/managerie_test_app/mg_stdin_command/"
    assert "multipart/form-data" in admin_client.get(url).content.decode()
    content = admin_client.post(
        url,
        {
            "operation": "count FF bytes",
            # This can't be interpreted as UTF-8
            "_managerie_stdin_file": io.BytesIO(b"\xff\x00\xff"),
        },
    ).content.decode()
    assert "Command executed successfully." in content
    assert "Found 2 FF bytes" in content


@pytest.mark.django_db
def test_mg_disabled_command(admin_client):
    url = "/admin/managerie/managerie_test_app/mg_disabled_command/"
    assert "Not Found" in admin_client.get(url).content.decode()


@pytest.mark.django_db
def test_staff_no_access(staff_client):
    # Test there's no access to these commands for staff users
    for command in ("mg_disabled_command", "mg_test_command"):
        url = f"/admin/managerie/managerie_test_app/{command}/"
        assert "Not Found" in staff_client.get(url).content.decode()


@pytest.mark.django_db
def test_staff_custom_access(staff_client):
    # Test there's access to mg_unprivileged_command for staff users
    url = "/admin/managerie/managerie_test_app/mg_unprivileged_command/"
    assert "Unprivileged" in staff_client.get(url).content.decode()
    content = staff_client.post(url, {}).content.decode()
    assert "Command executed successfully." in content


@pytest.mark.django_db
def test_outsider_no_access(client):
    # Test there's no access to these commands for outsiders
    for command in (
        "mg_disabled_command",
        "mg_test_command",
        "mg_unprivileged_command",
    ):
        url = f"/admin/managerie/managerie_test_app/{command}/"
        resp = client.get(url)
        assert resp.status_code == 302  # Redirect to login


@pytest.mark.django_db
def test_typed_choices_are_coerced(admin_client):
    url = "/admin/managerie/managerie_test_app/mg_typed_choices_command/"
    resp = admin_client.get(url).content.decode()
    # Integer defaults should still select the matching (string-valued) radio option
    assert re.search(r'<input[^>]+name="level"[^>]+value="2"[^>]+checked', resp)
    assert re.search(r'<input[^>]+name="verbosity"[^>]+value="1"[^>]+checked', resp)
    content = admin_client.post(url, {"verbosity": "2", "level": "3"}).content.decode()
    assert "Command executed successfully." in content
    data = json.loads(unescape(content[content.index("XXX:") + 4 : content.index(":XXX")]))
    assert data == {"level": [3, "int"], "verbosity": [2, "int"]}


def test_str_type_maps_to_charfield():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", type=str)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        form = ArgumentParserForm(parser=parser)
    assert isinstance(form.fields["name"], forms.CharField)


DOWNLOAD_COMMAND_URL = "/admin/managerie/managerie_test_app/mg_download_command/"


@pytest.mark.django_db
def test_download(admin_client):
    resp = admin_client.post(DOWNLOAD_COMMAND_URL, {"start": "2026-12-01", "end": ""})
    assert resp.status_code == 200
    assert resp["Content-Disposition"] == 'attachment; filename="download-2026.txt"'
    assert resp.getvalue().decode() == "päiviä: 30\n"


@pytest.mark.django_db
@pytest.mark.parametrize(("fail", "message"), [("error", "oh no"), ("exit", "&lt;exit: 1&gt;")])
def test_no_download_on_failure(admin_client, fail, message):
    resp = admin_client.post(DOWNLOAD_COMMAND_URL, {"start": "2026-12-01", "fail": fail})
    assert "Content-Disposition" not in resp
    assert message in resp.content.decode()


@pytest.mark.django_db
def test_invalid_custom_type_value(admin_client):
    resp = admin_client.post(DOWNLOAD_COMMAND_URL, {"start": "yesterday"})
    assert resp.context["form"].errors == {"start": ["Invalid fromisoformat value: 'yesterday'"]}

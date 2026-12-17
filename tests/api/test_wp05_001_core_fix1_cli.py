"""WP-05-001-CORE-FIX1: the ``roles`` install command, without a database (owner 2026-12-17).

The command refuses another auth mode before it reads anything else or connects (``PEEP_DATABASE_DSN`` here points to
nothing; a connection attempt would fail differently). Values are FIXTURE.
"""

import uuid

import pytest

from peep.identity import install


@pytest.fixture
def env(monkeypatch):
    for k, v in {"PEEP_LOCAL_USER": "PC01\\fixture", "PEEP_LOCAL_USER_ID": str(uuid.uuid4()),
                 "PEEP_TENANT_ID": str(uuid.uuid4()), "PEEP_ORGANISATION_ID": str(uuid.uuid4()),
                 "PEEP_DATABASE_DSN": "host=127.0.0.1 port=1 dbname=none connect_timeout=1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("PEEP_INSTALL_KEY_HASH_FILE", raising=False)
    return monkeypatch


@pytest.mark.parametrize("mode", ["OIDC", "", "local_single_user"])
def test_the_roles_command_is_refused_unless_the_install_is_local_single_user(env, capsys, mode):
    env.setenv("PEEP_AUTH_MODE", mode)
    assert install.main(["roles", "--roles", "AUTHOR,ADMINISTRATOR"]) == 1
    err = capsys.readouterr().err
    assert "ROLE_CHANGE_REFUSED" in err and "LOCAL_SINGLE_USER" in err


def test_the_roles_command_needs_the_roles_option(env, capsys):
    env.setenv("PEEP_AUTH_MODE", "LOCAL_SINGLE_USER")
    with pytest.raises(SystemExit) as e:
        install.main(["roles"])
    assert e.value.code == 2 and "--roles" in capsys.readouterr().err


def test_the_role_list_is_split_on_commas_without_rewriting_names():
    assert install.parse_roles("AUTHOR, REVIEWER,APPROVER") == ["AUTHOR", "REVIEWER", "APPROVER"]
    assert install.parse_roles("author,AUTHOR") == ["author", "AUTHOR"]     # refused later as unknown, not rewritten
    assert install.parse_roles("") == []

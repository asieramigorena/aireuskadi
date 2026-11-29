"""deploy/*.service: what systemd runs as root on the VM, at its start (aireuskadi.service) and every
five minutes (aireuskadi-update.service)."""

import re
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[1]
START = (DEPLOY / "aireuskadi.service").read_text()
UPDATE = (DEPLOY / "aireuskadi-update.service").read_text()


def option(text: str, name: str) -> list[str]:
    return re.findall(rf"^{name}=(.*)$", text, flags=re.MULTILINE)


def test_at_the_start_first_the_secrets_are_read_and_then_the_stack_starts_with_them():
    starts = option(START, "ExecStart")

    assert starts[0] == "/usr/local/sbin/aireuskadi-fetch-secrets"
    assert "--env-file /run/aireuskadi/secrets.env -f docker-compose.prod.yml up -d" in starts[1]


def test_there_is_no_password_in_them():
    for unit in (START, UPDATE):
        assert not re.search(r"PASSWORD\s*=\s*\S", unit)


def test_what_root_runs_is_in_a_folder_of_root_and_not_in_the_repository():
    # The units run as root. A script in the home of `ubuntu` could be changed by any process of
    # that user and run as root: they are installed in /usr/local/sbin.
    assert option(START, "ExecStart")[0].startswith("/usr/local/sbin/")
    assert option(UPDATE, "ExecStart") == ["/usr/local/sbin/aireuskadi-update"]

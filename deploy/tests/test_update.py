"""deploy/update.sh: what the timer of the VM runs every five minutes to keep it at `pro`.

The real thing needs git, Docker and the stack, so `git`, `runuser` and `docker` are fakes that
write down how they were called and answer what the test says: the commit of `pro`, the files that
changed, the services of the compose and the ones that are running.
"""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "update.sh"

FAKE_GIT = r"""#!/usr/bin/env bash
echo "git $*" >> "$FAKE_CALLS"
case "$1" in
  fetch) if [ -f "$FAKE_DIR/git-fails" ]; then echo "fatal: unable to access" >&2; exit 1; fi ;;
  rev-parse) cat "$FAKE_DIR/head" ;;
  diff) cat "$FAKE_DIR/changed" 2>/dev/null || true ;;
esac
"""
FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "docker $*" >> "$FAKE_CALLS"
case "$*" in
  *"config --services"*)
    if [ -f "$FAKE_DIR/compose-broken" ]; then echo "invalid compose file" >&2; exit 1; fi
    cat "$FAKE_DIR/services" ;;
  *"ps --services --status running"*) printf 'api-gateway\ngrafana\nredis\n' ;;
  *" exec -T redis "*) if [ -f "$FAKE_DIR/cache-fails" ]; then exit 1; fi ;;
  *" up -d --remove-orphans"*)
    if [ -f "$FAKE_DIR/up-fails" ]; then cat "$FAKE_DIR/up-fails" >&2; exit 1; fi
    if [ -f "$FAKE_DIR/up-fails-once" ]; then cat "$FAKE_DIR/up-fails-once" >&2; rm "$FAKE_DIR/up-fails-once"; exit 1; fi ;;
esac
"""
# runuser -u <user> -- <command...>: writes itself down and then runs the command, like the real one.
FAKE_RUNUSER = r"""#!/usr/bin/env bash
echo "runuser $*" >> "$FAKE_CALLS"
while [ "$1" != "--" ]; do shift; done
shift
exec "$@"
"""


@pytest.fixture
def vm(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, text in (("git", FAKE_GIT), ("docker", FAKE_DOCKER), ("runuser", FAKE_RUNUSER)):
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    (tmp_path / "repo").mkdir()
    (tmp_path / "secrets.env").write_text("POSTGRES_PASSWORD=x\n")
    (tmp_path / "head").write_text("bbb\n")
    (tmp_path / "services").write_text("postgres\ndb-init\napi-gateway\ngrafana\n")
    return tmp_path


def update(vm):
    env = {
        "PATH": f"{vm / 'bin'}:{os.environ['PATH']}",
        "FAKE_CALLS": str(vm / "calls.txt"),
        "FAKE_DIR": str(vm),
        "AIREUSKADI_REPO": str(vm / "repo"),
        "AIREUSKADI_SECRETS": str(vm / "secrets.env"),
        "AIREUSKADI_DEPLOYED": str(vm / "deployed"),
        "AIREUSKADI_INSTALLED_UPDATE": str(vm / "installed" / "aireuskadi-update"),
        "AIREUSKADI_INSTALLED_SECRETS": str(vm / "installed" / "aireuskadi-fetch-secrets"),
        "AIREUSKADI_VAULT_ENV": str(vm / "vault.env"),
        "AIREUSKADI_DOWN_TRIED": str(vm / "down-tried"),
    }
    result = subprocess.run(
        ["bash", str(SCRIPT)], check=False, env=env, capture_output=True, text=True
    )
    calls = (vm / "calls.txt").read_text().splitlines() if (vm / "calls.txt").exists() else []
    return result, [call for call in calls if call.startswith("docker")], calls


def compose(vm):
    return (
        f"docker compose --env-file .env --env-file {vm / 'secrets.env'} -f docker-compose.prod.yml"
    )


def test_a_new_commit_of_pro_is_deployed_and_remembered(vm):
    (vm / "deployed").write_text("aaa\n")

    result, docker, calls = update(vm)

    assert result.returncode == 0, result.stderr
    # The VM is a copy of pro: what someone changed by hand in the folder does not stop it.
    assert "git fetch --quiet origin pro" in calls
    assert "git reset --hard --quiet origin/pro" in calls
    assert all(
        call.startswith("runuser -u ubuntu --") for call in calls if call.startswith("runuser")
    )
    assert docker == [
        f"{compose(vm)} config --services",
        # Every image but the one of the database: a new PostgreSQL can change the format of the
        # data, so that one is changed by hand.
        f"{compose(vm)} pull --quiet db-init api-gateway grafana",
        f"{compose(vm)} up -d --remove-orphans",
        f"{compose(vm)} ps --services --status running",
        # The answers of the services that the gateway kept were made by the old version: they go.
        # Not the texts of the language model (aireuskadi:insight:...), which are kept for days.
        # (the fake writes the arguments down without their quotes)
        (
            f"{compose(vm)} exec -T redis sh -c "
            "set -o pipefail; redis-cli --scan --pattern 'aireuskadi:gateway:*' | xargs -r redis-cli del"
        ),
        "docker image prune --force",
    ]
    assert (vm / "deployed").read_text().strip() == "bbb"


def test_a_cache_that_cannot_be_emptied_does_not_make_the_deployment_fail(vm):
    (vm / "deployed").write_text("aaa\n")
    (vm / "cache-fails").write_text("")

    result, _, _ = update(vm)

    assert result.returncode == 0, result.stderr
    assert (vm / "deployed").read_text().strip() == "bbb"


def test_with_nothing_new_on_pro_nothing_is_pulled_or_started(vm):
    # The images of a promotion come with its commit: without a new commit there is nothing to do
    # (and db-init does not run every five minutes).
    (vm / "deployed").write_text("bbb\n")

    result, docker, _ = update(vm)

    assert result.returncode == 0
    assert docker == []


def test_the_services_that_mount_a_file_that_changed_are_created_again(vm):
    # A container sees a new version of a file that it mounts only when it is created again.
    (vm / "deployed").write_text("aaa\n")
    (vm / "changed").write_text("observability/grafana-alerts.yml\n")

    _, docker, calls = update(vm)

    assert "git diff --name-only aaa bbb -- observability" in calls
    # Only the ones that are running (grafana here): naming a stopped one would start it.
    assert docker[-2] == f"{compose(vm)} up -d --force-recreate --no-deps grafana"


def test_the_first_time_everything_is_deployed_and_the_mounted_files_are_read_again(vm):
    result, docker, _ = update(vm)

    assert result.returncode == 0, result.stderr
    assert f"{compose(vm)} up -d --remove-orphans" in docker
    assert f"{compose(vm)} up -d --force-recreate --no-deps grafana" in docker
    assert (vm / "deployed").read_text().strip() == "bbb"


def test_a_deployment_that_fails_is_not_remembered_so_the_next_time_tries_again(vm):
    (vm / "deployed").write_text("aaa\n")
    (vm / "up-fails").write_text("dependency failed to start: container db-init exited (1)")

    result, docker, _ = update(vm)

    assert result.returncode != 0
    assert (vm / "deployed").read_text().strip() == "aaa"
    # Any other failure leaves the stack that was running as it is: never a `down` for it.
    assert not any(call.endswith(" down") for call in docker)


# What the VM said on 2026-11-28 (Docker Compose 2.40.3): an old network of the stack, with another
# name, kept the subnet of a new one. A network whose settings changed Compose makes again itself.
POOL_OVERLAPS = (
    "failed to create network aireuskadi_grafana: Error response from daemon: invalid pool"
    " request: Pool overlaps with other one on this address space"
)


def test_a_subnet_that_an_old_network_keeps_is_freed_with_a_short_stop(vm):
    # The stack is stopped (its data stays; the old network goes) and started again: a minute or
    # two without the site.
    (vm / "deployed").write_text("aaa\n")
    (vm / "up-fails-once").write_text(POOL_OVERLAPS)

    result, docker, _ = update(vm)

    assert result.returncode == 0, result.stderr
    down = docker.index(f"{compose(vm)} down")
    up = f"{compose(vm)} up -d --remove-orphans"
    # `down` removes only the networks that are still in the compose: an old one that left it, and
    # that no container uses, goes too.
    prune = "docker network prune --force --filter label=com.docker.compose.project=aireuskadi"
    assert docker[down - 1 : down + 3] == [up, f"{compose(vm)} down", prune, up]
    assert (vm / "deployed").read_text().strip() == "bbb"


def test_a_network_that_cannot_be_made_again_is_stopped_only_once_for_a_commit(vm):
    # A subnet taken by a network that is not of the stack fails again after the `down`: the timer
    # must not stop the site every five minutes, it waits for someone to look.
    (vm / "deployed").write_text("aaa\n")
    (vm / "up-fails").write_text(POOL_OVERLAPS)
    first, docker, _ = update(vm)
    (vm / "calls.txt").unlink()

    second, docker_again, _ = update(vm)

    assert first.returncode != 0 and second.returncode != 0
    assert docker.count(f"{compose(vm)} down") == 1
    assert f"{compose(vm)} down" not in docker_again


def test_an_error_that_only_quotes_the_words_is_not_taken_for_a_network(vm):
    (vm / "deployed").write_text("aaa\n")
    (vm / "up-fails").write_text('exec: "Pool overlaps": executable file not found')

    result, docker, _ = update(vm)

    assert result.returncode != 0
    assert f"{compose(vm)} down" not in docker


def test_a_new_version_of_this_script_in_pro_is_installed_and_does_the_deployment(vm):
    # What is installed in /usr/local/sbin follows pro: nobody has to install it by hand.
    (vm / "deployed").write_text("aaa\n")
    (vm / "repo" / "deploy").mkdir()
    (vm / "repo" / "deploy" / "update.sh").write_text(SCRIPT.read_text())
    installed = vm / "installed" / "aireuskadi-update"
    installed.parent.mkdir()
    installed.write_text("#!/usr/bin/env bash\necho the old version\n")

    result, docker, calls = update(vm)

    assert result.returncode == 0, result.stderr
    assert installed.read_text() == SCRIPT.read_text()
    # The new version runs the deployment, from the start.
    assert calls.count("git fetch --quiet origin pro") == 2
    assert f"{compose(vm)} up -d --remove-orphans" in docker
    assert (vm / "deployed").read_text().strip() == "bbb"


def test_a_new_fetch_secrets_in_pro_is_installed_and_reads_the_vault_before_the_deployment(vm):
    # A secret that a new compose needs is in the file before the compose is read.
    (vm / "deployed").write_text("aaa\n")
    (vm / "vault.env").write_text("VAULT_ID=ocid1.vault.test\n")
    (vm / "repo" / "deploy").mkdir()
    new = '#!/usr/bin/env bash\necho "fetch-secrets $VAULT_ID" >> "$FAKE_CALLS"\n'
    (vm / "repo" / "deploy" / "fetch-secrets.sh").write_text(new)
    installed = vm / "installed" / "aireuskadi-fetch-secrets"
    installed.parent.mkdir()
    installed.write_text("#!/usr/bin/env bash\n")

    result, _, calls = update(vm)

    assert result.returncode == 0, result.stderr
    assert installed.read_text() == new
    read = calls.index("fetch-secrets ocid1.vault.test")
    assert read < calls.index(f"{compose(vm)} config --services")


def test_a_new_fetch_secrets_that_fails_is_not_installed_so_the_next_time_tries_again(vm):
    (vm / "deployed").write_text("aaa\n")
    (vm / "vault.env").write_text("VAULT_ID=ocid1.vault.test\n")
    (vm / "repo" / "deploy").mkdir()
    (vm / "repo" / "deploy" / "fetch-secrets.sh").write_text("#!/usr/bin/env bash\nexit 1\n")
    installed = vm / "installed" / "aireuskadi-fetch-secrets"
    installed.parent.mkdir()
    installed.write_text("#!/usr/bin/env bash\n")

    result, docker, _ = update(vm)

    assert result.returncode != 0
    assert installed.read_text() == "#!/usr/bin/env bash\n"
    assert not (vm / "installed" / "aireuskadi-fetch-secrets.new").exists()
    assert docker == []


@pytest.mark.parametrize("broken", ["syntax", "symlink", "symlinked folder"])
def test_a_version_of_this_script_that_cannot_run_is_not_installed(vm, broken):
    # Installed, it would run every time and could never deploy the commit that fixes it. A link is
    # never followed: it could point to any file of the VM, which root would copy.
    (vm / "deployed").write_text("aaa\n")
    script = vm / "repo" / "deploy" / "update.sh"
    if broken == "symlinked folder":
        (vm / "elsewhere").mkdir()
        (vm / "elsewhere" / "update.sh").write_text(SCRIPT.read_text())
        (vm / "repo" / "deploy").symlink_to(vm / "elsewhere")
    else:
        (vm / "repo" / "deploy").mkdir()
    if broken == "syntax":
        script.write_text("#!/usr/bin/env bash\nif then fi\n")
    elif broken == "symlink":
        (vm / "not-a-script").write_text("a file of the VM\n")
        script.symlink_to(vm / "not-a-script")
    installed = vm / "installed" / "aireuskadi-update"
    installed.parent.mkdir()
    installed.write_text("#!/usr/bin/env bash\necho the old version\n")

    update(vm)

    assert installed.read_text() == "#!/usr/bin/env bash\necho the old version\n"


def test_without_the_secrets_of_the_vault_it_does_nothing_and_waits_for_the_next_time(vm):
    # Right after a start of the VM, before aireuskadi.service has read the Vault.
    (vm / "secrets.env").unlink()

    result, _, calls = update(vm)

    assert result.returncode == 0
    assert calls == []


def test_if_git_fails_nothing_is_started_and_the_timer_sees_the_failure(vm):
    (vm / "git-fails").write_text("")

    result, docker, _ = update(vm)

    assert result.returncode != 0
    assert docker == []


@pytest.mark.parametrize("broken", ["compose-broken", "only-postgres"])
def test_if_the_compose_cannot_be_read_no_image_is_pulled(vm, broken):
    # An empty list of services would make `pull` pull every image, the database too.
    if broken == "compose-broken":
        (vm / "compose-broken").write_text("")
    else:
        (vm / "services").write_text("postgres\n")

    result, docker, _ = update(vm)

    assert result.returncode != 0
    assert not any(" pull " in call or " up " in call for call in docker)
    assert not (vm / "deployed").exists()

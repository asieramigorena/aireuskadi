#!/usr/bin/env bash
# Keeps the Oracle VM at what the branch `pro` says, with nobody connecting to it. Every five minutes
# (deploy/aireuskadi-update.timer) it makes the folder of the repository a copy of `pro` and, when
# `pro` has a commit that was not deployed yet, deploys it:
#   - a new version of this script or of fetch-secrets.sh in pro is installed first: this one only
#     if it can run (then the new one does the deployment), fetch-secrets.sh only once it has read
#     the Vault (a compose that needs a new secret finds it);
#   - it pulls the images (all but the database: a new PostgreSQL can change the format of the data,
#     so that one is changed by hand);
#   - `docker compose up -d` recreates the containers whose image or settings changed, and runs
#     db-init first (the services wait for it), so a new migration is applied before the new code
#     that needs it. --remove-orphans removes the containers of services that left the compose. A
#     network whose settings changed Compose makes again itself; an old network of the stack that
#     keeps the subnet of a new one ("Pool overlaps") is not: then, and only then, the stack is
#     stopped (`down`, its data stays) and started again, once for a commit (if that fails too, it
#     waits for someone to look instead of stopping the site every five minutes);
#   - the answers of the services that the gateway keeps in Redis were made by the old version:
#     they go (not the texts of the language model, which are kept for days);
#   - a container sees a new version of a file that it mounts from the repository (observability/)
#     only when it is created again, so the ones that mount a file that changed are;
#   - the images that nothing uses any more are deleted, or the disk of the VM fills up.
# The commit is written down only when all of that worked: a deployment that fails is tried again.
#
# It runs as root (installed in /usr/local/sbin, see aireuskadi-update.service): whoever can merge
# into pro can therefore run anything on the VM, which is why pro only takes reviewed pull requests.
# The new versions of the scripts are copied from the folder of the repository after the reset to
# pro, which the user ubuntu can write: that folder is trusted as much as pro, as it already was for
# the compose and the .env that root runs from it.
# git runs as the owner of the folder: run by root it would leave files of root in it.
set -euo pipefail

REPO="${AIREUSKADI_REPO:-/home/ubuntu/aireuskadi}"
OWNER="${AIREUSKADI_REPO_OWNER:-ubuntu}"
# Written by aireuskadi.service when the VM starts (deploy/fetch-secrets.sh): until it is there the
# stack cannot be started, so there is nothing to do yet.
SECRETS="${AIREUSKADI_SECRETS:-/run/aireuskadi/secrets.env}"
# The last commit that was deployed (StateDirectory of the unit).
DEPLOYED="${AIREUSKADI_DEPLOYED:-/var/lib/aireuskadi/deployed}"
# The folders whose files the services mount from the repository.
MOUNTED=(observability)
# Where this script and fetch-secrets.sh are installed (aireuskadi*.service run them from there),
# and the file with the OCID of the Vault that fetch-secrets.sh needs.
INSTALLED_UPDATE="${AIREUSKADI_INSTALLED_UPDATE:-/usr/local/sbin/aireuskadi-update}"
INSTALLED_SECRETS="${AIREUSKADI_INSTALLED_SECRETS:-/usr/local/sbin/aireuskadi-fetch-secrets}"
VAULT_ENV="${AIREUSKADI_VAULT_ENV:-/etc/aireuskadi/vault.env}"
# The commit for which the stack was already stopped once to make a network again.
DOWN_TRIED="${AIREUSKADI_DOWN_TRIED:-/var/lib/aireuskadi/down-tried}"

if [ ! -f "$SECRETS" ]; then
  exit 0
fi

cd "$REPO"
as_owner() { runuser -u "$OWNER" -- "$@"; }
# A copy of pro: a file changed by hand in the folder would make a `git pull` fail every time. The
# .env is not in git, so it stays.
as_owner git fetch --quiet origin pro
as_owner git reset --hard --quiet origin/pro
head=$(as_owner git rev-parse HEAD)
before=$(cat "$DEPLOYED" 2>/dev/null || true)
if [ "$head" = "$before" ]; then
  exit 0
fi

# Whether pro has a version of a script that is not the one installed. A link is never followed: it
# could point to any file of the VM, which root would copy.
newer() { [ ! -L deploy ] && [ -f "$1" ] && [ ! -L "$1" ] && ! cmp -s "$1" "$2"; }
# Written next to the installed one and then moved in its place: the script that is running is not
# changed under its feet.
if newer deploy/update.sh "$INSTALLED_UPDATE"; then
  # One that cannot run would run every time, and could never deploy the commit that fixes it.
  if ! bash -n deploy/update.sh; then
    echo "update: the update.sh of pro has an error: it is not installed" >&2
    exit 1
  fi
  install -m 755 deploy/update.sh "$INSTALLED_UPDATE.new"
  mv -f "$INSTALLED_UPDATE.new" "$INSTALLED_UPDATE"
  echo "update: a new version of update.sh is installed, and it does the deployment"
  exec "$INSTALLED_UPDATE"
fi
if newer deploy/fetch-secrets.sh "$INSTALLED_SECRETS"; then
  # The new version reads the Vault (the new compose can need a new secret) and is installed only
  # if it worked: if not, the next time tries again.
  install -m 755 deploy/fetch-secrets.sh "$INSTALLED_SECRETS.new"
  if ! (
    set -a
    # shellcheck disable=SC1090 # the file of the VM, written once by hand
    . "$VAULT_ENV"
    set +a
    "$INSTALLED_SECRETS.new"
  ); then
    rm -f "$INSTALLED_SECRETS.new"
    exit 1
  fi
  mv -f "$INSTALLED_SECRETS.new" "$INSTALLED_SECRETS"
fi

compose=(docker compose --env-file .env --env-file "$SECRETS" -f docker-compose.prod.yml)
# Only the names: `config` without --services prints the compose with the secrets written in it.
names=$("${compose[@]}" config --services)
services=$(grep -vx postgres <<<"$names" || true)
# An empty list would make `pull` pull every image, the database too.
if [ -z "$services" ]; then
  echo "update: the compose file has no services but the database" >&2
  exit 1
fi
# shellcheck disable=SC2086 # one word per service, on purpose
"${compose[@]}" pull --quiet $services
if ! output=$("${compose[@]}" up -d --remove-orphans 2>&1); then
  echo "$output" >&2
  # An old network keeps the subnet of a new one. Any other failure leaves the stack as it is.
  if ! grep -qE "failed to create network [^ ]+: .*Pool overlaps" <<<"$output"; then
    exit 1
  fi
  if [ "$(cat "$DOWN_TRIED" 2>/dev/null || true)" = "$head" ]; then
    echo "update: the stack was already stopped once for this commit: someone has to look" >&2
    exit 1
  fi
  echo "$head" >"$DOWN_TRIED"
  echo "update: a network changed: the stack is stopped and started again (its data stays)"
  "${compose[@]}" down
  # `down` removes only the networks that are still in the compose: an old one of the stack that
  # left it, and that no container uses any more, goes too.
  docker network prune --force --filter label=com.docker.compose.project=aireuskadi
  "${compose[@]}" up -d --remove-orphans
else
  echo "$output"
fi

running=$("${compose[@]}" ps --services --status running)
# The answers of the services that the gateway kept were made by the old version. Only those
# (aireuskadi:gateway:...): the texts of the language model are kept for days, and the logouts are
# in another Redis. If it cannot be done the deployment is not lost: the answers end within an hour.
if grep -qx redis <<<"$running"; then
  "${compose[@]}" exec -T redis sh -c \
    "set -o pipefail; redis-cli --scan --pattern 'aireuskadi:gateway:*' | xargs -r redis-cli del" >/dev/null ||
    echo "update: the old answers of the cache could not be emptied" >&2
fi

# The mounted files changed since the last deployment (all of them the first time): the services
# that are running are created again. Only those: naming a stopped one would start it.
if [ -z "$before" ] || [ -n "$(as_owner git diff --name-only "$before" "$head" -- "${MOUNTED[@]}")" ]; then
  again=$(grep -xE 'grafana|alloy|loki|prometheus' <<<"$running" || true)
  if [ -n "$again" ]; then
    # shellcheck disable=SC2086 # one word per service, on purpose
    "${compose[@]}" up -d --force-recreate --no-deps $again
  fi
fi

docker image prune --force
echo "$head" >"$DEPLOYED"

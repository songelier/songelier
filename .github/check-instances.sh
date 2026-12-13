#!/usr/bin/env bash
# Runs instances/songelier-instances against real containers: two instances
# that must not reach each other, updates that work and one that doesn't, and
# removal. Uses a registry, folder and instances of its own, and removes them.
#
#   docker compose build && .github/check-instances.sh
set -euo pipefail
cd "$(dirname "$0")/.."

work=$(mktemp -d)
registry=127.0.0.1:${REGISTRY_PORT:-5099}
export SONGELIER_INSTANCES=$work/instances
export SONGELIER_REPOSITORY=$registry/songelier
export SONGELIER_START_TIMEOUT=60
a=check-a b=check-b

instances() { instances/songelier-instances "$@"; }
in_app() { instances compose "$1" exec -T app "${@:2}"; }
say() { echo "ok: $*"; }
fail() { echo "FAILED: $*" >&2; exit 1; }

clean_up() {
  code=$?
  # Not with the script that is being checked.
  for name in $a $b; do
    docker ps -aq --filter "label=com.docker.compose.project=songelier-$name" | xargs docker rm -f
  done >/dev/null 2>&1 || true
  # The files in here belong to the app's user.
  docker run --rm --user 0 -v "$work:/work" songelier find /work -mindepth 1 -delete >/dev/null 2>&1 || true
  docker rm -f songelier-check-proxy songelier-check-registry >/dev/null 2>&1 || true
  for name in $a $b; do
    docker volume ls -q --filter "label=com.docker.compose.project=songelier-$name" | xargs docker volume rm
    docker network rm "songelier-$name"
  done >/dev/null 2>&1 || true
  docker images -q "$SONGELIER_REPOSITORY" | sort -u | xargs docker rmi -f >/dev/null 2>&1 || true
  rm -rf "$work" || true
  exit $code
}
trap clean_up EXIT

# Versions 1 and 2 are the image as built. Version 3 ruins the database and stops.
docker run -d --name songelier-check-registry -p "$registry:5000" registry:3 >/dev/null
publish() {
  docker build -q -t "$SONGELIER_REPOSITORY:$1" -t "$SONGELIER_REPOSITORY:latest" - >/dev/null
  docker push -q "$SONGELIER_REPOSITORY:$1" >/dev/null
  docker push -q "$SONGELIER_REPOSITORY:latest" >/dev/null
}
for _ in $(seq 20); do curl -sf "http://$registry/v2/" >/dev/null && break; sleep 0.5; done
publish 1 <<<'FROM songelier
LABEL org.opencontainers.image.version=1'

# --- Creating ---

created=$(instances create $a --admin anna --address https://a.example)
grep -q "https://a.example/set-password#" <<<"$created" || fail "no invite link: $created"
# b keeps its music in a folder of the server's, and takes a mail server.
mkdir -p "$SONGELIER_INSTANCES/$b" "$work/music-b"
chmod 777 "$work/music-b"
printf 'SONGELIER_SMTP_HOST=mail.invalid\nSONGELIER_MAIL_FROM=b@example.com' >"$SONGELIER_INSTANCES/$b/settings.env"
cat >"$SONGELIER_INSTANCES/$b/compose.override.yaml" <<EOF
services:
  app:
    volumes: ["$work/music-b:/music"]
EOF
instances create $b --admin bo --address https://b.example >/dev/null 2>&1 &&
  fail "an Admin without an email address, though there is a mail server"
instances create $b --admin bo --email bo@example.com --address https://b.example >/dev/null ||
  fail "creating can't be finished after a mistake"
instances create $a --admin eve >/dev/null 2>&1 && fail "an instance was created twice"
instances create ../x --admin eve >/dev/null 2>&1 && fail "a name that is a path"
say "creating instances"

# --- Isolation ---

docker run -d --name songelier-check-proxy --network songelier-$a songelier sleep infinity >/dev/null
docker network connect songelier-$b songelier-check-proxy
# On every network it is on, not just the one it should be on.
addresses_of() {
  docker inspect "$(instances compose "$1" ps -q app)" \
    --format '{{range .NetworkSettings.Networks}}{{println .IPAddress}}{{end}}' | sed '/^$/d'
}
get='import sys, urllib.request as r; r.urlopen(f"http://{sys.argv[1]}:8000/api/health", timeout=3)'
reaches() { # <from> <to>
  for host in "songelier-$2" $(addresses_of "$2"); do
    in_app "$1" python -c "$get" "$host" 2>/dev/null && return
  done
  return 1
}
reaches $a $b && fail "$a reaches $b"
reaches $b $a && fail "$b reaches $a"
for name in $a $b; do
  for host in "songelier-$name" $(addresses_of "$name"); do
    docker exec songelier-check-proxy python -c "$get" "$host" || fail "the proxy can't reach $host"
  done
  [ "$(addresses_of "$name" | wc -l)" -eq 1 ] || fail "$name is on more than one network"
done
say "instances can't reach each other, the proxy reaches both"

for name in $a $b; do
  container=$(instances compose "$name" ps -q app)
  [ -z "$(docker port "$container")" ] || fail "$name publishes a port"
  [ "$(in_app "$name" id -u)" = 10001 ] || fail "$name runs as another user"
  in_app "$name" grep -q "^CapBnd:.0*$" /proc/1/status || fail "$name can have capabilities"
  instances compose "$name" exec -T --user 0 app touch /app/x 2>/dev/null && fail "$name can write to its image"
  in_app "$name" printenv SONGELIER_SECRET_KEY >>"$work/secrets"
  docker inspect "$container" --format '{{range .Mounts}}{{println .Source}}{{end}}' | sed '/^$/d' >>"$work/mounts"
  [ -z "$(find "$SONGELIER_INSTANCES/$name/settings.env" -perm +077 2>/dev/null ||
    find "$SONGELIER_INSTANCES/$name/settings.env" -perm /077)" ] || fail "others can read the settings of $name"
done
[ "$(sort -u "$work/secrets" | wc -l)" -eq 2 ] || fail "the instances share a secret key"
[ "$(sort -u "$work/mounts" | wc -l)" -eq 12 ] || fail "the instances share storage: $(cat "$work/mounts")"
say "locked down, with storage and a secret key of their own"

# A visitor can claim to come from anywhere; the proxy adds where they do.
docker exec songelier-check-proxy python -c '
import urllib.error, urllib.request as r
request = r.Request("http://songelier-check-a:8000/api/session", b"""{"username": "anna", "password": "wrong"}""",
    {"Content-Type": "application/json", "X-Forwarded-For": "198.51.100.1, 203.0.113.9"})
try: r.urlopen(request)
except urllib.error.HTTPError: pass'
log=$(instances compose $a logs app)
grep -q "Failed login: anna, from 203.0.113.9" <<<"$log" || fail "the visitor's address is lost: $log"
say "the app sees visitors' own addresses"

# --- Updating ---

in_app $a sh -c 'mkdir /music/Testers && echo sound >/music/Testers/song.mp3'
in_app $b sh -c 'echo sound >/music/song.mp3'
members() { in_app "$1" python -c '
import sqlite3; print(*[n for n, in sqlite3.connect("/data/songelier.db").execute("select username from members")])'; }
version() { in_app "$1" printenv CHECK_VERSION || true; }

publish 2 <<<'FROM songelier
ENV CHECK_VERSION=2
LABEL org.opencontainers.image.version=2'
instances update >/dev/null 2>"$work/log" || fail "updating: $(cat "$work/log")"
[ "$(version $a) $(version $b)" = "2 2" ] || fail "not updated: $(instances list)"
[ "$(members $a) $(members $b)" = "anna bo" ] || fail "Members were lost"
say "updating all instances"

publish 3 <<<'FROM songelier
LABEL org.opencontainers.image.version=3
CMD ["sh", "-c", "echo ruined >/data/songelier.db; echo no luck; exit 1"]'
instances update >"$work/log" 2>&1 && fail "a version that doesn't start counts as an update"
grep -q "no luck" "$work/log" || fail "the log of the failed version isn't shown: $(cat "$work/log")"
[ "$(version $a) $(version $b)" = "2 2" ] || fail "not put back: $(instances list)"
[ "$(members $a) $(members $b)" = "anna bo" ] || fail "the database wasn't put back"
[ "$(instances list | grep -cw healthy)" -eq 2 ] || fail "not running: $(instances list)"
say "an update that fails is put back"

# --- Removing ---

echo no | instances remove $a >/dev/null 2>&1 && fail "removed without the name"
echo $a | instances remove $a --save "$work/a.tar" >/dev/null 2>"$work/log" || fail "removing: $(cat "$work/log")"
saved=$(tar -tf "$work/a.tar")
grep -q "^music/Testers/song.mp3$" <<<"$saved" || fail "the music isn't in the copy"
grep -q "^data/songelier.db$" <<<"$saved" || fail "the database isn't in the copy"
[ "$(members $b)" = bo ] || fail "removing $a did something to $b"
echo $b | instances remove $b >/dev/null 2>"$work/log" || fail "removing: $(cat "$work/log")"
[ -z "$(ls -A "$work/music-b")" ] || fail "music was left in the server's folder"
for name in $a $b; do
  left=$(
    docker ps -aq --filter "label=com.docker.compose.project=songelier-$name"
    docker volume ls -q --filter "label=com.docker.compose.project=songelier-$name"
    docker network ls -q --filter "name=^songelier-$name$"
    ls -d "$SONGELIER_INSTANCES/$name" 2>/dev/null || true
  )
  [ -z "$left" ] || fail "left of $name: $left"
done
say "removing an instance leaves nothing, and a saved copy has everything"

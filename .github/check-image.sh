#!/usr/bin/env bash
# Starts the image the way compose.yaml locks it down, and checks that it is
# locked down and that the app still works in there: logging in, an Import,
# playing (the original, Range requests, conversions) and a backup. Uses
# containers, volumes and a music folder of its own, and removes them after.
#
#   docker compose build && .github/check-image.sh
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=songelier-check
export SONGELIER_PORT=${SONGELIER_PORT:-8099}
SONGELIER_MUSIC=$(mktemp -d)
export SONGELIER_MUSIC
chmod 777 "$SONGELIER_MUSIC" # the app's user isn't the one running this
work=$(mktemp -d)
# Settings of its own, whatever is in .env.
export SONGELIER_ENV_FILE=$work/env
secret=$(openssl rand -base64 32)
echo "SONGELIER_SECRET_KEY=$secret" >"$SONGELIER_ENV_FILE"
url=http://127.0.0.1:$SONGELIER_PORT

clean_up() {
  code=$?
  [ $code -eq 0 ] || docker compose logs --tail 50 || true
  # The music belongs to the app's user, so the app removes it.
  docker compose exec -T app sh -c 'rm -rf /music/*' >/dev/null 2>&1 || true
  docker compose down --volumes --timeout 5 >/dev/null 2>&1 || true
  rm -rf "$work" "$SONGELIER_MUSIC" || true
  exit $code
}
trap clean_up EXIT

say() { echo "ok: $*"; }
fail() { echo "FAILED: $*" >&2; exit 1; }
app() { docker compose exec -T app "$@"; }

docker compose up --detach --no-build --wait
grep -q 'id="app"' <<<"$(curl -sS --fail "$url/")" || fail "the web app isn't served"
say "the app is healthy"

[ "$(app id -u)" = 10001 ] || fail "the app runs as $(app id -u)"
docker compose exec -T --user 0 app touch /app/x 2>/dev/null && fail "the image can be written to"
app grep -q "^CapBnd:.0*$" /proc/1/status || fail "the app can have capabilities"
app grep -q "^NoNewPrivs:.1$" /proc/1/status || fail "privileges can be gained"
say "ordinary user, read-only image, no capabilities"

app songelier create-member anna --password "correct horse" >/dev/null
cookie=$(curl -sS -D - -o /dev/null -H 'Content-Type: application/json' \
  -d '{"username": "anna", "password": "correct horse"}' "$url/api/session" |
  tr -d '\r' | sed -n 's/^set-cookie: \(__Host-session=[^;]*\).*/\1/ip')
[ -n "$cookie" ] || fail "no login"
api() { curl -sS --fail -H "Cookie: $cookie" "$@"; }
say "logging in"

# More than Python keeps in memory, so it passes through /tmp.
app sh -c 'ffmpeg -v error -f lavfi -i anoisesrc=duration=30 -ac 2 -c:a alac \
  -metadata title=Noise -metadata artist=Testers -metadata album=Checks /tmp/song.m4a
  cat /tmp/song.m4a; rm /tmp/song.m4a' >"$work/song.m4a"
api -F "files=@$work/song.m4a" "$url/api/inbox" >/dev/null
wait_for_jobs() {
  for _ in $(seq 60); do
    [ "$(api "$url/api/jobs?active=true")" = '{"jobs":[]}' ] && return
    sleep 0.5
  done
  fail "a job takes too long: $(api "$url/api/jobs")"
}
wait_for_jobs
id=$(api "$url/api/inbox" | sed -n 's/.*"tracks":\[{"id":\([0-9]*\).*/\1/p')
[ -n "$id" ] || fail "the song isn't in the Inbox: $(api "$url/api/jobs")"
api -H 'Content-Type: application/json' -d "{\"track_ids\": [$id]}" \
  "$url/api/inbox/add-to-collection" >/dev/null
wait_for_jobs
[ -f "$SONGELIER_MUSIC/Testers/Checks/Noise.m4a" ] || fail "the song isn't in the music folder"
say "Import, and adding to the Collection"

api -o "$work/song.flac" "$url/api/tracks/$id/stream"
[ "$(head -c 4 "$work/song.flac")" = fLaC ] || fail "no FLAC"
[ "$(api -r 0-99 -o /dev/null -w '%{http_code}' "$url/api/tracks/$id/stream")" = 206 ] || fail "no seeking"
key=$(api -H 'Content-Type: application/json' -d '{"name": "check"}' "$url/api/me/api-keys" |
  sed -n 's/.*"key":"\([^"]*\)".*/\1/p')
api -o "$work/small.mp3" "$url/rest/stream?apiKey=$key&id=tr-$id&maxBitRate=64"
app test -f "/transcode-cache/mp3-64/$id.mp3" || fail "no smaller copy"
say "playing, seeking and converting"

app songelier backup >/dev/null
app sh -c 'ls /backups/songelier-*.db' >/dev/null || fail "no backup"
app grep -q "$key" /data/songelier.db /data/songelier.db-wal && fail "the API key is in the database"
app sh -c "grep -q '$key' /backups/*.db" && fail "the API key is in the backup"
say "backup, without a usable API key in it"

docker compose restart --timeout 10 app >/dev/null 2>&1
docker compose up --detach --no-build --wait >/dev/null 2>&1
grep -q anna <<<"$(api "$url/api/me")" || fail "the data didn't survive a restart"
say "a restart keeps the data"

link=$(app songelier create-member bo | sed -n 's/.*set-password#//p')
[ -n "$link" ] || fail "no invite link"
curl -sS --fail -H 'Content-Type: application/json' -o /dev/null \
  -d "{\"token\": \"$link\", \"password\": \"correct horse\"}" "$url/api/password-links/use" ||
  fail "the invite link doesn't work"
say "joining with an invite link"

log=$(docker compose logs app)
grep -q "Failed login\|api/session" <<<"$log" || fail "the log says nothing"
grep -q "$link" <<<"$log" && fail "the invite link is in the log"
grep -q "$key" <<<"$log" && fail "the API key is in the log"
say "no API key or invite link in the log"

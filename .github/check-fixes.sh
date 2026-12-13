#!/usr/bin/env bash
# Fails when an image has a serious security problem that a fix exists for.
# Problems without a fix don't count: there is nothing to do about those.
#
#   .github/check-fixes.sh [image:tag]    (songelier:latest if none is given)
#
# It sees Debian's packages and the Python ones. The npm packages end up inside
# the web app, where it can't tell them apart: Dependabot watches those.
set -euo pipefail

image=${1:-songelier:latest}
# Version 0.77.0, as exactly this build: scanners have been hijacked before. It
# fetches today's list of problems itself, so an older scanner does no harm.
scanner=aquasec/trivy@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
# It gets a copy of the image, and no access to Docker or the registry.
docker save "$image" --output "$work/image.tar"
chmod 755 "$work" && chmod 644 "$work/image.tar"
docker run --rm --volume "$work:/work:ro" "$scanner" image --input /work/image.tar \
  --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 \
  --no-progress --table-mode detailed
echo "ok: no serious problem in $image has a fix"

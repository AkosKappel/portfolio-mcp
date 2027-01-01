#!/usr/bin/env bash
# Deploys a new portfolio-mcp image. Run in the deploy folder (~/deploy/portfolio-mcp):
#   ./deploy.sh              the commit of the latest green CI run on main
#   ./deploy.sh sha-1234567  a specific image tag (also how to roll back)
# Steps: check the image exists, switch IMAGE_TAG, pull, start, wait for the health check,
# run the smoke test against the public URL. Every deploy is appended to deploys.log.
set -euo pipefail
cd "$(dirname "$0")"

repo=AkosKappel/portfolio-mcp
image=ghcr.io/akoskappel/portfolio-mcp
url=$(grep '^PUBLIC_URL=' .env | cut -d= -f2-)

if [[ $# -ge 1 ]]; then
  tag=$1
else
  sha=$(gh run list -R "$repo" --workflow ci.yml --branch main --status success \
    --limit 1 --json headSha --jq '.[0].headSha')
  [[ -n "$sha" ]] || { echo "No green CI run on main found" >&2; exit 1; }
  tag="sha-${sha:0:7}"
fi

# The container decides what is running: .env already names the new tag when a deploy fails.
# One that is up but failed the smoke test is deployed again too.
container=$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' portfolio-mcp-prod-app 2>/dev/null || true)
if [[ "$container" == "$image:$tag healthy" && "$(tail -n 1 deploys.log 2>/dev/null)" != *" failed" ]]; then
  echo "Already running $tag"
  exit 0
fi
running=${container%% *}
running=${running##*:}
# The last version that deployed well, other than this one.
previous=$(awk -v tag="$tag" '$NF == "ok" && $(NF - 1) != tag { last = $(NF - 1) } END { print last }' deploys.log 2>/dev/null || true)
docker manifest inspect "$image:$tag" >/dev/null ||
  { echo "Image $image:$tag not found on GHCR" >&2; exit 1; }

echo "Deploying $tag (running: ${running:-none})"
sed -i "s/^IMAGE_TAG=.*/IMAGE_TAG=$tag/" .env
docker compose pull -q app
docker compose up -d

echo -n "Waiting for the app to be healthy"
state=starting
for _ in $(seq 1 30); do
  state=$(docker inspect -f '{{.State.Health.Status}}' portfolio-mcp-prod-app 2>/dev/null || true)
  [[ "$state" == "healthy" ]] && break
  echo -n .
  sleep 2
done
echo " $state"

# A connector that just started needs a few seconds to register (Cloudflare answers 530).
result=failed
if [[ "$state" == "healthy" ]]; then
  for _ in $(seq 1 6); do
    if ./smoke.sh "$url"; then
      result=ok
      break
    fi
    sleep 5
  done
fi
echo "$(date -Iseconds) ${running:-none} -> $tag $result" >>deploys.log

if [[ "$result" != ok ]]; then
  echo "Deploy of $tag failed. Logs: docker compose logs app nginx" >&2
  if [[ -n "$previous" ]]; then
    echo "Back to the previous version: ./deploy.sh $previous" >&2
  fi
  exit 1
fi
echo "Deployed $tag"

#!/usr/bin/env bash
# Local demo on one Linux/macOS machine with Docker. Same as demo_setup.ps1:
# creates .env with random secrets (if missing), starts the stack, prints the setup token.
# Usage: scripts/demo_setup.sh [stop]
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "${1:-start}" = "stop" ]; then docker compose down; exit 0; fi
docker info >/dev/null 2>&1 || { echo "Docker is not running" >&2; exit 1; }
rnd() { head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "${1:-40}"; }
if [ ! -f .env ]; then
  s1=$(rnd); s2=$(rnd); s3=$(rnd); key=$(rnd 40)$(rnd 40); tok=$(rnd)
  sed -e "s/REPLACE_WITH_RANDOM_SECRET_1/$s1/; s/REPLACE_WITH_RANDOM_SECRET_2/$s2/g; s/REPLACE_WITH_RANDOM_SECRET_3/$s3/g" \
      -e "s/REPLACE_WITH_RANDOM_64_CHAR_SECRET/$key/; s/REPLACE_WITH_RANDOM_SETUP_TOKEN/$tok/" \
      -e 's/^EXAM_ALLOWED_EMAIL_DOMAINS=.*/EXAM_ALLOWED_EMAIL_DOMAINS=[]/; s/^EXAM_ALLOWED_NETWORKS=.*/EXAM_ALLOWED_NETWORKS=[]/' \
      .env.example > .env
  chmod 600 .env; echo "Created .env with new random secrets."
fi
docker compose up -d --build
for _ in $(seq 60); do curl -fs http://localhost:3000/health/live >/dev/null 2>&1 && break; sleep 5; done
echo; echo "Demo is running:  http://localhost:3000"
echo "First visit: choose 'Set up organisation' and paste this one-time setup token:"
grep '^EXAM_BOOTSTRAP_TOKEN=' .env | cut -d= -f2-

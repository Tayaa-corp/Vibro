#!/usr/bin/env bash
# Monte la maquette, lance les tests, puis supprime conteneurs et volumes.
# Les arguments vont à pytest : ./lancer.sh -k coupure
set -euo pipefail
cd "$(dirname "$0")"
export ADMIN="$(head -c 24 /dev/urandom | base64 | tr -d '/+=')"
mkdir -p resultats
trap 'docker compose logs --no-log-prefix depot > resultats/depot.log 2>&1; docker compose down --volumes --remove-orphans >/dev/null 2>&1' EXIT
docker compose down --volumes --remove-orphans >/dev/null 2>&1
docker compose build --quiet certificats
docker compose run --rm tests pytest -p no:cacheprovider tests "$@"

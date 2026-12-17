#!/usr/bin/env bash
# Usage : ./lancer.sh            charge l'échantillon, construit Silver, lance les tests et écrit le rapport
#         ./lancer.sh sql "..."  interroge Silver
#         ./lancer.sh stop       supprime les conteneurs
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  (umask 077; printf 'CH_MDP=%s\nCLE_TICKET=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env)
fi
mkdir -p resultats
case "${1:-tout}" in
  tout)
    docker compose up -d --build --wait clickhouse
    docker compose run --rm --build outil
    docker compose run --rm outil python -m ingestion.rapport | tee resultats/rapport.md
    ;;
  sql)  docker compose exec clickhouse sh -c 'clickhouse-client --user vibro --password "$CLICKHOUSE_PASSWORD" --format PrettyCompact -q "$1"' _ "$2" ;;
  stop) docker compose down -v ;;
  *)    echo "commande inconnue : $1" >&2; exit 2 ;;
esac

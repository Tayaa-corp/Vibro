#!/bin/sh
# Lance charge.py sur une passerelle fraîchement démarrée et relève sa mémoire maximale.
set -eu
cd "$(dirname "$0")"
mkdir -p resultats
# La maquette partage la machine : ne pas démarrer sans marge de mémoire.
libre=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
[ "$libre" -ge 1800 ] || { echo "mémoire disponible insuffisante : ${libre} Mo" >&2; exit 1; }
docker compose restart sftpgo >/dev/null 2>&1; sleep 4
cpu0=$(docker compose exec -T sftpgo sh -c "awk '/usage_usec/{print \$2}' /sys/fs/cgroup/cpu.stat")
ligne=$(docker compose exec -T client timeout "${DUREE_MAX:-240}" python charge.py --nettoyer "$@" | tail -1)
hwm=$(docker compose exec -T sftpgo sh -c "awk '/VmHWM/{print int(\$2/1024)}' /proc/1/status" || echo null)
cpu1=$(docker compose exec -T sftpgo sh -c "awk '/usage_usec/{print \$2}' /sys/fs/cgroup/cpu.stat")
echo "${ligne%\}}, \"sftpgo_memoire_max_mo\": ${hwm}, \"sftpgo_cpu_s\": $(( (cpu1 - cpu0) / 1000000 ))}" | tee -a resultats/charge.jsonl

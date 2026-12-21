#!/bin/sh
# Tâche planifiée du magasin (voie 2). Usage : envoi.sh <dossier d'export>
# Le distant `depot:` vient de la configuration rclone du magasin.
set -eu
src=$1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# La liste est figée une fois pour toutes. Ne pas passer ces filtres à `copy` :
# ils s'appliquent aussi au dépôt, et un fichier reçu à l'instant y deviendrait
# invisible, donc renvoyé.
# --min-age  laisse la caisse finir d'écrire son export
# --max-age  fenêtre de rattrapage après une coupure de liaison
rclone lsf "$src" --files-only --max-depth 1 \
  --min-age "${AGE_MIN:-5m}" --max-age "${AGE_MAX:-8d}" \
  --include '*.csv' --include '*.xml' --include '*.json' --include '*.txt' \
  > "$tmp/liste"

# --inplace           pas de fichier .partial à renommer : le compte n'a pas ce droit
# --sftp-set-modtime  le compte ne modifie pas les dates ; S3 garde la date de réception
set -- --inplace --sftp-set-modtime=false --transfers 1 --checkers 2 --retries 1

cycle() {
  : > "$tmp/empreintes.sha256"
  if [ -s "$tmp/liste" ]; then
    # Passe 1 : fichiers absents ou de taille différente.
    rclone copy "$src" depot:brut "$@" --files-from-raw "$tmp/liste" --size-only || return 1
    # Passe 2 : fichiers modifiés depuis leur réception, même à taille égale.
    rclone copy "$src" depot:brut "$@" --files-from-raw "$tmp/liste" --update || return 1
    rclone hashsum sha256 "$src" --files-from-raw "$tmp/liste" \
      --output-file "$tmp/empreintes.sha256" || return 1
  fi
  # Les empreintes partent en dernier, même vides. Elles révèlent ce que les deux
  # passes auraient manqué, et servent de signal de vie du magasin.
  rclone copyto "$tmp/empreintes.sha256" depot:brut/empreintes.sha256 "$@" --ignore-times
}

# Boucle du script, pas `--retries` : rclone ne réessaie pas un échec de connexion.
# Un cycle rejoué ne renvoie que ce qui manque.
n=1
until cycle "$@"; do
  [ "$n" -lt "${ESSAIS:-10}" ] || exit 1
  n=$((n + 1))
  sleep "${PAUSE:-120}"
done

---
title: Intégration continue
type: dev
scope: [dev]
status: draft
updated: 2026-12-09
description: Ce que la CI contrôle, quand elle le fait, et ce que chaque partie du code doit fournir pour être contrôlée.
---

# Intégration continue

!!! abstract "En bref"
    - Le lint et le typecheck tournent à **chaque push**, sur toutes les branches.
    - Les tests tournent seulement sur une **PR vers `main`**, hors brouillon.
    - Un job ne tourne que si sa partie a bougé **et** existe déjà dans le dépôt.
    - La protection de `main` exige deux contrôles : **Lint OK** et **Tests OK**.

## Quand la CI tourne

| Événement | `lint.yml` | `tests.yml` |
|---|---|---|
| Push sur une branche, `main` comprise | Oui | Non |
| PR vers `main`, prête à relire | Non : le push du commit l'a déjà fait | Oui |
| PR vers `main` en brouillon | Non | Non, jusqu'au passage en « ready for review » |
| PR vers une autre branche | Non | Non |
| Lancement à la main | Tout ce qui existe | Tout ce qui existe |

Lancement à la main : onglet Actions, ou `gh workflow run tests.yml --ref <branche>`.

Le lint ne tourne pas une seconde fois à l'ouverture de la PR. Son statut s'attache au commit poussé et s'affiche déjà sur la PR.

## Ce qui est contrôlé

| Partie | Lint et typecheck (`lint.yml`) | Tests (`tests.yml`) |
|---|---|---|
| Python (`ingestion/`, `orchestration/`) | `ruff format --check`, `ruff check`, `mypy` | `pytest tests/unit` |
| dbt (`transform/`) | `sqlfluff lint`, `dbt parse` | Dans l'E2E : `dbt build` |
| Pipeline complet | — | `pytest tests/e2e` sur un ClickHouse jetable |
| Infra (`infra/`) | `tofu fmt -check`, `tofu validate`, `ansible-lint` | — |
| Documentation | `mkdocs build --strict` | — |
| Workflows (`.github/`) | `actionlint` | — |

Une modification de `pyproject.toml` ou de `uv.lock` relance Python, dbt et l'E2E. Une modification de `data/` relance les tests Python : les tests d'adaptateur lisent les vrais fichiers du client.

## Ce que chaque partie doit fournir

La CI s'allume partie par partie, au premier commit qui crée le fichier déclencheur. Le dossier exact reste à acter dans l'ADR 0001 (arborescence du code). S'il change, mettre à jour `.github/actions/detect-changes/action.yml`.

| Partie | Fichier déclencheur | Contrat |
|---|---|---|
| Python | `pyproject.toml` et `uv.lock` à la racine | `uv sync --locked` installe tout, ruff, mypy, pytest, dbt et sqlfluff compris. Cibles de mypy dans `[tool.mypy]` |
| Tests unitaires | `tests/unit/` | Aucune base, aucun réseau |
| dbt | `transform/dbt_project.yml` | `transform/profiles.yml` lit l'hôte et les identifiants dans les variables `CLICKHOUSE_*`. Règles sqlfluff dans `transform/.sqlfluff` |
| E2E | `tests/e2e/` | Les fixtures chargent `data/` dans bronze par les adaptateurs, lancent `dbt build`, puis vérifient le gold et le cloisonnement |
| Infra | `infra/tofu/*.tf`, `infra/ansible/*.yml` | `tofu validate` sans backend ni identifiants |

Variables fournies au job E2E : `CLICKHOUSE_HOST`, `CLICKHOUSE_PORT` (8123), `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD`, `CLICKHOUSE_DATABASE`, `DBT_PROJECT_DIR`, `DBT_PROFILES_DIR`. Le conteneur ClickHouse autorise la création de rôles et de row policies : le test de cloisonnement peut les créer.

## Optimisations

- **Pas de doublon** : le lint tourne au push, les tests à la PR. Jamais les deux sur le même commit.
- **Filtrage par chemin** : une PR de documentation ne lance ni Python ni ClickHouse.
- **Annulation** : un nouveau push annule le run en cours de la même branche ou de la même PR. Sur `main`, chaque run va au bout.
- **Cache** : environnement uv (clé `uv.lock`), paquets dbt (clé `package-lock.yml`), providers OpenTofu (clé `.terraform.lock.hcl`).
- **Contrôles agrégés** : seuls **Lint OK** et **Tests OK** sont exigés. Ajouter un job ne demande pas de modifier la protection de `main`.

## Protection de `main`

Dans GitHub, réglages du dépôt, *Branches* ou *Rulesets* :

1. Exiger une pull request avant le merge.
2. Exiger les contrôles **Lint OK** et **Tests OK**.

**Lint OK** vient d'un push sur le dépôt. Une PR ouverte depuis un fork ne l'aura donc jamais. Ce cas ne se présente pas : l'équipe travaille dans le dépôt.

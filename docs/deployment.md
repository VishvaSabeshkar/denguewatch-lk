# Deployment

This document describes how the website is deployed, how new data is published, and how secrets and access are protected.

## 1. Overview

```mermaid
flowchart LR
    dag["publish_dashboard<br/>(Airflow, local)"] -->|"data commit"| repo["GitHub<br/>main branch"]
    dev["Maintainer"] -->|"code push"| repo
    repo -->|"code changes only"| ci["GitHub Actions<br/>checks"]
    repo -->|"every push"| build["Vercel<br/>build"]
    build --> cdn["Static website"]
    visitor["Browser"] -->|"HTTPS"| cdn
```

| Part | Environment |
| --- | --- |
| Airflow, dbt, PostgreSQL | Local machine, Docker Compose |
| Website | Vercel, Hobby plan |
| Checks | GitHub Actions |

The pipeline is not deployed to a server. The containers are described in [Architecture](architecture.md#4-deployment).

## 2. Website

| Setting | Value |
| --- | --- |
| Repository | `VishvaSabeshkar/denguewatch-lk` |
| Production branch | `main` |
| Root directory | `frontend` |
| Framework preset | Vite |
| Environment variables | None |

Vercel installs the packages, runs `npm run build` and serves the result. The website reads its data from `frontend/public/data/`, so a data commit is enough to update it.

`frontend/vercel.json` sends every path except `data/`, `geo/` and `assets/` to `index.html`. This makes addresses such as `/districts` work when they are opened directly.

## 3. Security headers

The response headers are defined in `frontend/vercel.json`.

| Header | Effect |
| --- | --- |
| `Content-Security-Policy` | Scripts, styles, fonts and data are loaded only from the website itself. Forms and embedding are not allowed |
| `Strict-Transport-Security` | Browsers use HTTPS only, for two years |
| `X-Frame-Options` | The website cannot be shown inside a frame |
| `X-Content-Type-Options` | Browsers do not guess file types |
| `Referrer-Policy` | Other websites receive only the domain, not the full address |
| `Permissions-Policy` | Camera, microphone, location, payment and USB access are turned off |
| `Cross-Origin-Opener-Policy` | Windows of other websites cannot access the page |

Fonts are part of the website, so no third-party service is contacted. In December 2026 the website received the grade A+ from securityheaders.com and Mozilla Observatory.

A new external script, font or data source is blocked by the Content Security Policy until it is added there.

## 4. Data publishing

`publish_dashboard` commits the exported JSON files through the GitHub Git Data API.

1. The four files in `exports/dashboard_data/` are checked.
2. The current files on `main` are read from GitHub.
3. The Git blob hash of each file is compared.
4. If `latest.json`, `history.json` or `yearly.json` has changed, all changed files are uploaded.
5. One commit is created with the message `Update dashboard data (week of <date>) [automated]`.
6. The branch is moved to the new commit without force.

`meta.json` contains the export time and is different after each run. A change in this file alone does not create a commit.

This DAG is the only writer of `frontend/public/data/`. The local export folder is excluded from Git, so data commits do not conflict with code changes.

## 5. Secrets

Secrets are stored in `.env` in the project folder. The file is excluded from Git. `.env.example` lists the variables without values.

| Variable | Purpose |
| --- | --- |
| `AIRFLOW_UID` | User ID for files written by the container |
| `AIRFLOW_JWT_SECRET` | Key for internal Airflow requests |
| `GITHUB_TOKEN` | Token for publishing |
| `GITHUB_REPO` | Repository in the form `owner/name` |

### GitHub token

| Property | Value |
| --- | --- |
| Type | Fine-grained personal access token |
| Repository access | This repository only |
| Permission | Contents: read and write |
| Lifetime | 90 days |

The current token expires around 10 March 2027. To renew it:

1. Create a new token on GitHub with the same settings.
2. Replace `GITHUB_TOKEN` in `.env`.
3. Run `docker compose up -d` to restart Airflow with the new value.

An expired token affects publishing only. The website stays online with the last published data. Error messages of the DAG never contain the token.

## 6. Local access

- Airflow (port 8080) and PostgreSQL (port 5433) are bound to `127.0.0.1` and cannot be reached from other machines.
- Airflow has no login page, and the database passwords in `docker-compose.yaml` are simple values for local use. Both are acceptable only because of this restriction. They must be changed before the containers are run on a server.

## 7. Checks before deployment

GitHub Actions runs on every push and pull request to `main`, except for commits that change only `frontend/public/data/`. The jobs are described in [Testing](testing.md#4-continuous-integration).

Branch protection is not enabled. A failed check is reported but does not block the push.

An earlier version of the website can be restored in two ways: with a `git revert` of the commit on `main`, or by selecting an earlier deployment in the Vercel dashboard.

## Related documents

- [Architecture](architecture.md): containers and design principles
- [Pipeline](pipeline.md): export and publishing DAGs
- [Operations](operations.md): weekly routine and troubleshooting
# CI/CD Pipeline: Jenkins → Trivy → GHCR → Argo CD

![CI](https://github.com/girishbhatheja/cicd-pipeline-demo/actions/workflows/ci.yml/badge.svg)

An end-to-end delivery pipeline for a small Python API. Every commit is linted, tested, built into a hardened container image, **scanned for vulnerabilities**, pushed to GitHub Container Registry, and **deployed to Kubernetes through GitOps**. Jenkins never touches the cluster directly.

## Pipeline

```mermaid
flowchart LR
    dev[git push] --> j[Jenkins]
    subgraph Jenkins pipeline
      t[Lint + pytest<br/>in Python container] --> b[docker build<br/>multi-stage, non-root]
      b --> s[Trivy scan<br/>fail on CRITICAL]
      s --> p[Push to GHCR]
      p --> g[Bump image tag in<br/>helm/sample-app/values.yaml]
    end
    j --> t
    g -->|commit [skip ci]| repo[(Git)]
    repo -->|watches| argo[Argo CD]
    argo -->|rolling update| k8s[Kubernetes]
    k8s -->|/metrics| prom[Prometheus + Grafana]
```

## What it demonstrates

| Area | Implementation |
|---|---|
| **Pipeline as code** | Declarative `Jenkinsfile` with build-name tagging, JUnit reports, conditional stages, cleanup in `post` |
| **Jenkins as code** | Controller built from `jenkins/Dockerfile` with plugins pre-installed. Admin user, credentials and the pipeline job are all defined in `jenkins/casc.yaml` (JCasC + Job DSL), so there is no clicking in the UI |
| **Testing** | pytest with coverage, ruff linting, run inside a throwaway `python:3.13-slim` container |
| **Container security** | Multi-stage build, non-root UID 10001, read-only root filesystem, all Linux capabilities dropped, Trivy gate on CRITICAL CVEs |
| **GitOps deploy** | Jenkins only commits a new image tag; Argo CD (see [k8s-platform-gitops](https://github.com/girishbhatheja/k8s-platform-gitops)) syncs it. `[skip ci]` prevents build loops |
| **Zero-downtime rollout** | `maxUnavailable: 0`, readiness and liveness probes on `/healthz` |
| **Observability** | The app exports Prometheus metrics (`app_http_requests_total`, latency histogram). A `ServiceMonitor` is shipped with the Helm chart, and an alert fires when the 5xx rate exceeds 5% |
| **Second CI system** | GitHub Actions runs tests, `helm lint` and Trivy on every PR for fast feedback |

## The app

A tiny inventory API (Flask + gunicorn):

| Endpoint | Description |
|---|---|
| `GET /` | Service name and deployed version |
| `GET /healthz` | Health probe |
| `GET /api/servers?status=running` | List servers |
| `GET /api/servers/<id>` | One server |
| `GET /metrics` | Prometheus metrics |

## Run it locally

```bash
# App only
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
docker build -t sample-app . && docker run -p 8080:8080 sample-app
curl localhost:8080/api/servers

# Jenkins, fully configured
cd jenkins
cp .env.example .env        # add a GitHub fine-grained token
docker compose up -d --build
open http://localhost:8081  # job "sample-app" already exists
```

## Repository layout

```
app/main.py                 # Flask API + Prometheus metrics
tests/                      # pytest
Dockerfile                  # multi-stage, non-root
Jenkinsfile                 # build → test → scan → push → GitOps
jenkins/                    # Jenkins controller as code (Dockerfile, plugins, JCasC, compose)
helm/sample-app/            # chart Argo CD deploys (Deployment, Service, Ingress, ServiceMonitor)
.github/workflows/ci.yml    # PR checks
```

## What I would change for production

- Run builds on ephemeral Kubernetes agents instead of the controller with a mounted Docker socket
- Build images with BuildKit or Kaniko (no Docker daemon), and sign them with cosign
- Promote between `dev` → `staging` → `prod` with separate values files and PR-based approvals
- Use Argo CD Image Updater or webhooks instead of SCM polling

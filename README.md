# WatchTower

A universal digital monitoring platform for websites, APIs, network services, infrastructure and digital content.

## Overview

WatchTower provides a centralized interface for configuring monitoring targets, executing automated checks, analyzing historical results and receiving actionable alerts.

The project is developed incrementally, evolving from a modular full-stack application into a distributed, cloud-native platform.

## Features

### MVP — In development

- [ ] HTTP/HTTPS availability monitoring
- [ ] TCP connectivity monitoring
- [ ] Monitor management dashboard
- [ ] Historical check results
- [ ] Automated scheduled checks
- [ ] Incident detection and recovery
- [ ] Telegram notifications

## Technology Stack

| Component | Technology | Status |
|---|---|---|
| Frontend | Angular / TypeScript | Planned |
| Backend | Python / FastApi/ Uvicorn | Planned |
| Database | PostgreSQL | Planned |
| Background services | C# / .NET | Planned |
| Messaging | RabbitMQ | Planned |
| Cache | Redis | Planned |
| Containerization | Docker | Planned |
| Orchestration | Kubernetes | Planned |
| CI/CD | GitHub Actions | Planned |
| GitOps | Helm / ArgoCD | Planned |
| Infrastructure | AWS / Terraform | Planned |
| Observability | Prometheus / Grafana | Planned |

## Repository Structure

```text
watchtower/
├── apps/
│   ├── api/
│   └── frontend/
├── docs/
│   └── decisions/
├── .gitignore
└── README.md
```

## Development Roadmap

1. Full-stack application foundation
2. Docker and Docker Compose
3. Distributed background processing
4. Advanced monitoring capabilities
5. Kubernetes orchestration
6. CI/CD and GitOps
7. Observability
8. AWS cloud infrastructure
9. Distributed monitoring agents

## Development Practices

- Incremental, working releases
- Feature branches and pull requests
- Automated testing
- Documented architecture decisions
- Infrastructure as Code
- Security by design

## Project Status

Early development — Sprint 1.

## Deploy the API on RKE2

Use a kubeconfig pointing to your RKE2 cluster and a PostgreSQL database
reachable from its Pods. Run these commands from the repository root.
Replace the example registry with one your nodes can pull from.

```bash
IMAGE=alextsi037/team/watchtower:0.1.0
docker build -t "$IMAGE" apps/api
docker push "$IMAGE"
kubectl create namespace watchtower
```

Prepare a private file outside the repository using the five keys in
[apps/api/.env.example](apps/api/.env.example). Set DB_HOST to the PostgreSQL
service DNS name or external hostname. Use plain KEY=value lines without
quotes. The lab server shares the API Pod and listens only on loopback.

```bash
kubectl -n watchtower create secret generic watchtower-db \
  --from-env-file="$HOME/watchtower-db.env"
helm upgrade --install watchtower ./charts/watchtower -n watchtower \
  --set-string image="$IMAGE" --wait
helm test watchtower -n watchtower
kubectl -n watchtower port-forward svc/watchtower 8000:80
```

Open [the API docs](http://localhost:8000/docs) or check
[readiness](http://localhost:8000/health/ready). The Service is cluster-only.
For a private registry, add `--set 'imagePullSecrets[0].name=regcred'` to
Helm using an existing pull Secret in the same namespace. To reuse a database
Secret with another name, set `--set databaseSecret=my-secret`.

The API checks PostgreSQL for readiness but keeps monitors in memory.
Pod restarts and upgrades clear monitors. The chart runs one replica and
upgrades briefly interrupt service. Checks currently support only the bundled
lab targets, such as `http://127.0.0.1:8081/healthy`.

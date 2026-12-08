# Architecture Diagrams

Mermaid sources for the k3s-starter architecture. Render with any Mermaid-compatible viewer (GitHub, `mermaid.live`, `mmdc`, docsify).

| # | File | Type | What it shows |
|---|------|------|---------------|
| 1 | [`01-overview.mmd`](01-overview.mmd) | `flowchart TB` | High-level system context — all 4 phases, actors, and cross-phase wiring |
| 2 | [`02-infrastructure.mmd`](02-infrastructure.mmd) | `flowchart TB` | AWS infrastructure in detail (VPC, subnet, IGW, SG, EC2, AMI, key generation, outputs) |
| 3 | [`03-bootstrapping.mmd`](03-bootstrapping.mmd) | `sequenceDiagram` | Ansible bootstrap sequence (`bootstrap.yml` + `deploy-argocd.yml`) and kubeconfig handoff |
| 4 | [`04-gitops.mmd`](04-gitops.mmd) | `flowchart TB` | GitOps layer — ArgoCD controllers, 3 Application CRs, Helm values, namespace targets |
| 5 | [`05-observability.mmd`](05-observability.mmd) | `flowchart LR` | Observability pipelines — metrics (ServiceMonitor→Prometheus→Grafana) and logs (Promtail→Loki→Grafana) |
| 6 | [`06-cicd.mmd`](06-cicd.mmd) | `flowchart TB` | CI for Terraform, Ansible and Kubernetes on pushes and PRs targeting `main`. Argo CD tracks the workload repository’s HEAD independently. |
| 7 | [`07-request-flow.mmd`](07-request-flow.mmd) | `flowchart TB` | Runtime request flow through Traefik → Service → Pod, plus Grafana/Loki access |
| 8 | [`08-lifecycle.mmd`](08-lifecycle.mmd) | `stateDiagram-v2` | End-to-end lifecycle from `git clone` to `terraform destroy`, including dev inner loop |

## Rendering

### GitHub
GitHub renders `.mmd` as plain text by default. To preview inline, either:
- Embed with ````mermaid` fences in markdown, or
- Use the live editor below

### CLI (mermaid-cli)

```bash
npm i -g @mermaid-js/mermaid-cli
for f in docs/architecture/*.mmd; do
  mmdc -i "$f" -o "${f%.mmd}.svg" -b white
done
```

### Live editor
Paste any file's contents at https://mermaid.live

## Source of truth
Diagrams are derived from:
- `terraform/main.tf`, `variables.tf`, `backend.tf`, `outputs.tf`, `inventory.tmpl`
- `ansible/bootstrap.yml`, `ansible/deploy-argocd.yml`
- `kubernetes/argocd/*.yaml`, `kubernetes/sample-app/*.yaml`
- `app/main.py`, `app/Dockerfile`
- `.github/workflows/ci.yml`
- `docs/getting-started.md`

Update diagrams when any of the above changes.

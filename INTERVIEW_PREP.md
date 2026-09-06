# k3s-starter — Interview Prep

> Source of truth: `README.md`, `docs/getting-started.md`, `docs/limitations.md`, `docs/architecture/*.mmd` (01–08), `terraform/*`, `ansible/*`, `kubernetes/argocd/*`, `app/main.py`, `.github/workflows/ci.yml`. Numbers below are quoted from code — use them verbatim under pressure.

---

## 0. How to use this doc + diagram map

Open `docs/architecture/README.md` alongside. Point to diagrams as you talk:

| When you say... | Show |
|---|---|
| "End-to-end flow" | `01-overview.mmd` (all 4 phases) + `08-lifecycle.mmd` (clone→destroy) |
| "What Terraform actually builds" | `02-infrastructure.mmd` — VPC 10.0.0.0/16, SG, EC2 |
| "How we get from EC2 to Ready node" | `03-bootstrapping.mmd` — sequence, idempotency, kubeconfig rewrite |
| "Why GitOps / what Argo syncs" | `04-gitops.mmd` — 3 Application CRs, Helm charts, `prune+selfHeal` |
| "How we know it works" | `05-observability.mmd` — ServiceMonitor 15s, Loki, RED dashboards |
| "How we prevent bad merges" | `06-cicd.mmd` — `terraform-ci` vs `ansible-ci` gates |
| "How traffic hits the app" | `07-request-flow.mmd` — SG → Traefik → ClusterIP → Pod |

If asked something you haven't built, pivot: *"Not in this iteration — per `docs/limitations.md` — but the seam is ArgoCD, so I'd add it as a new Application with..."*

---

## 1. Elevator pitches

### 30-second
> "k3s-starter is a reproducible, production-like k3s platform on AWS. Terraform provisions a VPC and EC2, Ansible idempotently installs k3s and fetches kubeconfig, ArgoCD takes over as the GitOps control plane, and three Argo Applications declaratively sync a FastAPI workload plus kube-prometheus-stack and Loki. Verified via Traefik ingress, Prometheus ServiceMonitor, and Grafana at grafana.local."

### 2-minute (add this)
> "Strict dependency order — Terraform before Ansible before k3s before Argo before workloads — so `terraform apply && ansible-playbook bootstrap.yml` gives you `kubectl get nodes → Ready` with no manual scp. CI gates every PR with `fmt -check`, `validate`, `tflint`, and `ansible-lint`; CD is pull-based — Git is the single source of truth, Argo prunes and self-heals drift. Intentionally local Terraform state and single-node to keep the starter cheap and cloneable; S3+Dynamo, HA, TLS, and alert routing are documented as the production evolution."

### One-liner for resume
> Provisioned via Terraform, configured via Ansible, deployed via ArgoCD GitOps, observable via Prometheus/Grafana/Loki — on k3s.

---

## 2. End-to-end narrative (follow `08-lifecycle.mmd`)

Tell it as a state machine. Quote file paths:

1. **Clone** → `terraform init` — backend is `local` at `terraform.tfstate` today (`terraform/backend.tf:13`). S3+Dynamo block is commented with reasoning (chicken-and-egg for a starter).
2. **Provision** → `terraform apply` — creates VPC `10.0.0.0/16`, subnet `10.0.1.0/24` in AZ `names[0]`, IGW + route `0.0.0.0/0 → IGW`, SG `k3s-sg` (22/80/443/6443 + self all + egress all), EC2 `t3.small` gp3 20GB Ubuntu 24.04 Noble (owner `099720109477`), optional `tls_private_key` + `k3s-starter-key.pem` `0400`. Renders `inventory.ini` via `inventory.tf` + `inventory.tmpl` (`[k3s_cluster]` + `ansible_user=ubuntu`). Outputs `node_public_ips` + `ssh_command`. (`02-infrastructure.mmd`)
3. **Bootstrap** → `ansible-playbook bootstrap.yml` — Play 1 on `k3s_cluster` (`become: yes`): ensure `curl`, `stat /usr/local/bin/k3s` gate, `curl -sfL https://get.k3s.io | sh -` only if absent, `systemd k3s active` retry 10×5s, `fetch /etc/rancher/k3s/k3s.yaml → ../kubeconfig flat`. Play 2 on `localhost`: `replace 127.0.0.1:6443` with `hostvars[groups['k3s_cluster'][0]]['inventory_hostname']`. Verify `KUBECONFIG=./kubeconfig kubectl get nodes`. Idempotent by design. (`03-bootstrapping.mmd`)
4. **GitOps** → `ansible-playbook deploy-argocd.yml` — guards `stat ../kubeconfig`, `kubectl create ns argocd` (ignore AlreadyExists), `kubectl apply -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml`, `wait deployment/argocd-server --timeout=300s`. Then `kubectl apply -f kubernetes/argocd/*.yaml`. (`03-bootstrapping.mmd`)
5. **Sync** → 3 Argo Applications: `fastapi-sample-app` (path `kubernetes/sample-app`, `targetRevision: HEAD`, auto `prune+selfHeal`, dest `default`), `kube-prometheus-stack` chart `56.6.0` (prometheus-community, ns `observability`, `CreateNamespace=true`, Grafana sidecar `grafana_dashboard: "1"` + Loki datasource `http://loki-stack.observability.svc.cluster.local:3100`), `loki-stack` chart `2.10.2` (grafana, Loki bare + Promtail enabled). (`04-gitops.mmd`, `kubernetes/argocd/*.yaml`)
6. **Verify** → `curl -i http://<node-ip>/health`, add `grafana.local → <node-ip>` to `/etc/hosts`, `http://grafana.local` login `admin / prom-operator`, Explore Loki `{app="fastapi-sample"}`. Destroy with `terraform destroy`. (`docs/getting-started.md:68`)

---

## 3. Deep dives — what to say per layer

### 3.1 Provisioning (Terraform) — show `02-infrastructure.mmd`

**Say:** "Four variables — `aws_region` default `us-east-1`, `instance_type` `t3.small`, `node_count` 1, `ssh_key_name` empty means generate. VPC has `enableDnsHostnames`+`Support`. Subnet has `mapPublicIpOnLaunch`. SG opens exactly 22/80/443/6443; internal `self` rule anticipates >1 node. Conditional `count` on `tls_private_key`/`aws_key_pair`/`local_file` avoids leaking keys when user supplies one."

**Why local state?** Starter must be cloneable without pre-existing bucket. `backend.tf` documents the S3+Dynamo production switch. Call it out before they do — it shows you read `docs/limitations.md:15`.

**Gotcha to mention:** `README.md:49` checklist still says "remote state with S3 and DynamoDB — x" but code is local. If asked, say: "README is aspirational; `terraform/backend.tf` and `docs/limitations.md` are the truth — local for starter, S3+Dynamo for team/prod."

### 3.2 Bootstrapping (Ansible + k3s) — show `03-bootstrapping.mmd`

**Say:** "Two plays in one file — the second is `connection: local` to rewrite kubeconfig. Gate is `stat /usr/local/bin/k3s` so reruns are safe. Wait uses `systemd` until `ActiveState==active`. Fetch is `flat: yes` to `../kubeconfig` at repo root so `KUBECONFIG=$(pwd)/kubeconfig` works from docs."

**Why k3s not kubeadm/EKS?** Lightweight, bundles Traefik (so Ingress works with no extra controller), single binary, CNCF conformant, cheaper for interview demo. Trade-off: embedded sqlite/etcd, single-node HA gap (see limitations).

**Why Ansible not bash?** Idempotency, inventory from Terraform, readable diff in PRs, lintable (`ansible-lint` in CI).

### 3.3 GitOps (ArgoCD) — show `04-gitops.mmd`

**Say:** "Argo is installed imperatively once (Ansible), then everything else is declarative. Three Applications all `automated: prune+selfHeal` + `CreateNamespace=true` for observability. FastAPI app tracks `HEAD` on `k3-starter.git` path `kubernetes/sample-app` → namespace `default`. Monitoring/Loki pull Helm charts, not raw manifests — values inline in the Application CR."

**Pull vs push:** "CI never gets cluster creds. Argo's controller + repo-server poll Git; drift is self-healed. Push model (`kubectl apply` from Actions) would need kubeconfig in secrets and leaves drift undetected."

**Helm values worth quoting:** `grafana.ingress.enabled + ingressClassName: traefik + hosts: grafana.local`, `sidecar.dashboards.enabled label=grafana_dashboard`, `prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false` (so our ServiceMonitor is discovered), `additionalDataSources` Loki URL.

### 3.4 Workload (FastAPI) — reference `kubernetes/sample-app/manifests.yaml`, `app/main.py`

**Say:** "Deployment 1 replica, `your-dockerhub-username/fastapi-k3s:latest` `Always`, requests 100m/128Mi limits 250m/256Mi, liveness+readiness on `/health` 5s delay 10s period. Service ClusterIP `:80→8000`. Ingress `kubernetes.io/ingress.class: traefik` path `/` Prefix. ServiceMonitor `port: http` interval `15s` path `/metrics`. App is instrumented with `prometheus-fastapi-instrumentator` — `Instrumentator().instrument(app).expose(app)` adds `/metrics`. Dockerfile is `python:3.11-slim` + `uvicorn main:app --host 0.0.0.0 --port 8000`."

**Endpoints to recite:** `GET /` welcome, `GET /health` `{status: ok, message: Hello from k3s!}`, `GET /metrics` Prometheus exposition.

### 3.5 Observability — show `05-observability.mmd`

**Say:** "Two pipelines, one Grafana. Metrics: Pod `/metrics` → ServiceMonitor → Prometheus (nil selectors disabled so label match works) → Grafana datasource. Logs: container stdout/stderr → Promtail DaemonSet → Loki → Grafana datasource `http://loki-stack.observability.svc.cluster.local:3100` → Explore LogQL `app=fastapi-sample`. Custom dashboard is a ConfigMap `fastapi-dashboard` label `grafana_dashboard: "1"` imported by Grafana sidecar — panels: `sum(rate(http_requests_total[1m])) by handler`, `sum(rate(http_requests_total{status=~"5.."}[1m]))`, `histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, handler))`."

**Interview trap:** "No alert routing yet — Alertmanager fires but has no receiver. Prod fix is Slack/Email/PagerDuty webhook in `observability.yaml` values (`docs/limitations.md:23`)."

### 3.6 CI — show `06-cicd.mmd`

**Say:** "Two jobs, both on `push` and `pull_request` to `main`. `terraform-ci` working-directory `terraform`: checkout v4, setup-terraform 1.5.0, `fmt -check` continue-on-error, `init -backend=false`, `validate`, setup-tflint 0.50.3 `tflint --init && tflint -f compact`, then `plan` only on PR and only if `AWS_ACCESS_KEY_ID` secret exists (else skip with message). `ansible-ci` working-directory `ansible`: setup-python 3.10, `pip install ansible ansible-lint`, `ansible-lint bootstrap.yml`. No CD in Actions — CD is Argo."

**What CI is NOT:** "Not building/pushing the FastAPI image — that's still manual `docker build` + push. Next iteration would add it."

### 3.7 Runtime request flow — show `07-request-flow.mmd`

**Say:** "User `curl http://<node-ip>/health` → SG 80 → Traefik ingress controller (bundled) → Ingress rule `/` → Service `fastapi-service:80` → Pod `uvicorn :8000`. Grafana is host-based: `grafana.local` in `/etc/hosts → <node-ip>` → Traefik → Grafana :3000. Kubelet probes `/health` for both liveness and readiness. Verification triad: `curl /health`, `curl /metrics`, `kubectl --kubeconfig=./kubeconfig get pods -A`."

---

## 4. Decisions & trade-offs (say these proactively)

| Decision | Chose | Rejected | Why | Cost of choice |
|---|---|---|---|---|
| State backend | `local` (`backend.tf:13`) | S3+Dynamo | Starter cloneable with zero pre-reqs; avoids bucket chicken-and-egg | No team locking/sharing — documented prod switch |
| Cluster | k3s single-node | EKS / kubeadm HA | Bundled Traefik, single binary, t3.small cheap, CNCF conformant | No HA, sqlite/etcd, node=SPOF |
| Config mgmt | Ansible 2 plays | Bash / cloud-init | Inventory from Terraform, idempotent (`stat` gate, systemd retry), lintable | Extra tool to learn |
| CD model | ArgoCD pull | Actions push `kubectl apply` | No creds in CI, drift self-heal, Git is source of truth | Argo itself is imperative bootstrap |
| Ingress | Traefik (k3s default) | NGINX | Zero install | Less ecosystem familiarity |
| Metrics | kube-prometheus-stack 56.6.0 via Argo Helm | Manual Prometheus | Dashboards + CRDs + sidecar import in one chart | Heavy chart, version pinning needed |
| Logs | loki-stack 2.10.2 Promtail | Alloy / EFK | Smallest viable, same Grafana | Promtail is legacy vs Alloy |
| CI split | Two jobs, plan only on PR | Single job / always plan | Fast feedback, no AWS creds required to lint | Plan not run on push without secrets |

---

## 5. Limitations — own them (mirror `docs/limitations.md`)

State each with prod fix — interviewers grade honesty:

1. **Single-node, no HA** (`limitations.md:7`) — ASG or 3+ nodes + external datastore.
2. **No TLS / cert-manager** (`:11`) — ArgoCD+Grafana are HTTP/self-signed; prod: `cert-manager` + `ClusterIssuer` Route53 + Let's Encrypt.
3. **Local state, no locking** (`:15`) — uncomment S3 backend + DynamoDB table.
4. **Grafana HTTP + basic auth only** (`:19`) — `admin/prom-operator` over HTTP, no OIDC; prod: TLS + OAuth proxy / Grafana SSO.
5. **Alerts not routed** (`:23`) — Alertmanager has no receiver; prod: Slack/Email/PagerDuty in `observability.yaml`.
6. **No app DB / embedded k3s datastore** (`:27`) — prod: RDS + `ExternalSecretsOperator`/`SOPS`.

---

## 6. Demo script (exact commands from `docs/getting-started.md`)

Keep a terminal ready. Narrate while typing:

```bash
# 1 — Provision
cd terraform && terraform init && terraform apply
# → note: inventory.ini rendered, outputs: node_public_ips, ssh_command

# 2 — Bootstrap
cd ../ansible && ansible-playbook bootstrap.yml
cd .. && export KUBECONFIG=$(pwd)/kubeconfig && kubectl get nodes
# → Ready

# 3 — GitOps
cd ansible && ansible-playbook deploy-argocd.yml
kubectl apply -f ../kubernetes/argocd/fastapi-app.yaml
kubectl apply -f ../kubernetes/argocd/observability.yaml
kubectl apply -f ../kubernetes/argocd/loki.yaml
kubectl get applications -n argocd   # Healthy/Synced

# 4 — Verify app + observability
curl -i http://<node-public-ip>/health
# /etc/hosts: <node-ip> grafana.local
# http://grafana.local  admin / prom-operator  → FastAPI Metrics dashboard
# Grafana Explore → Loki → {app="fastapi-sample"}

# Teardown
cd terraform && terraform destroy
```

If offline, walk the diagrams instead — same narrative, no AWS spend.

---

## 7. Q&A bank

### Infra / Terraform
- **Why VPC `10.0.0.0/16` + subnet `10.0.1.0/24`?** Room for >1 AZ later; single AZ keeps starter simple; `data.aws_availability_zones.names[0]` picks first.
- **Why `mapPublicIpOnLaunch=true`?** No NAT/bastion — direct SSH/kube API for starter.
- **Why conditional `tls_private_key`?** Respects `ssh_key_name` if user supplies one; else generates `k3s-starter-key.pem` `0400` and `aws_key_pair`.
- **How to add a second node?** Bump `var.node_count`, rerun apply; SG `self` already allows inter-node all. Then re-run Ansible (inventory has 2 IPs).
- **State drift?** `terraform plan` on PR catches it; `terraform destroy` is clean — no orphans by design.

### k3s / Kubernetes
- **k3s vs k8s?** Lightweight CNCF conformant distro, same API, less RAM — ideal for `t3.small` 2GB. Uses containerd + embedded datastore.
- **What does `get.k3s.io | sh -` install?** k3s server (apiserver, scheduler, controller, kubelet, Traefik, etc.) as systemd unit.
- **Resource sizing?** Pod requests 100m/128Mi, limits 250m/256Mi — leaves headroom on t3.small.
- **Why ClusterIP not LoadBalancer?** No cloud LB needed; Traefik NodePort/HostPort via SG 80 handles ingress.

### Ansible
- **Prove idempotency.** `stat /usr/local/bin/k3s` guards install; `systemd state=started` is convergent; second run skips download.
- **Why `fetch` + `replace`?** k3s writes `127.0.0.1:6443`; must rewrite to public IP via `hostvars[groups['k3s_cluster'][0]]['inventory_hostname']` for remote kubectl.
- **Why `deploy-argocd.yml` is `connection: local`?** It only runs `kubectl` against local kubeconfig — no SSH.

### ArgoCD / GitOps
- **What does `prune+selfHeal` do?** Deletes resources removed from Git; reverts manual `kubectl edit` drift.
- **Why `targetRevision: HEAD` for app but pinned chart versions for observability?** App benefits from HEAD tracking; charts pin to `56.6.0`/`2.10.2` for reproducibility.
- **What if Argo itself drifts?** Bootstrap is the only imperative seam — reapply `deploy-argocd.yml`; everything else is declarative.

### Observability
- **How does Prometheus find the FastAPI?** ServiceMonitor label `app: fastapi-sample` + `serviceMonitorSelectorNilUsesHelmValues: false` + endpoint `port: http path: /metrics interval: 15s`.
- **Dashboard auto-provision?** ConfigMap `grafana_dashboard: "1"` + Grafana sidecar `dashboards.enabled`.
- **LogQL example?** `Explore → Loki → {app="fastapi-sample"}` or `{app="fastapi-sample"} |= "error"`.
- **Three RED panels are?** Rate `http_requests_total`, Error rate `status=~"5.."`, Latency `histogram_quantile(0.95, http_request_duration_seconds_bucket)`.

### Networking / Traefik
- **Why `kubernetes.io/ingress.class: traefik`?** k3s bundles Traefik; no extra install.
- **Grafana host routing?** Ingress host `grafana.local` + local `/etc/hosts` → node IP; Traefik routes by Host header to `grafana:3000`.
- **SG 6443?** Remote `kubectl` via kube API.

### CI
- **What fails a PR?** `terraform validate`, `tflint`, `ansible-lint`, or `terraform plan` error (when creds present). `fmt -check` is warning-only (`continue-on-error`).
- **Why `init -backend=false` first?** Lint/validate without S3 creds; full `init` only for `plan` on PR with secrets.

### Security / Prod hardening
- **Biggest gaps?** No TLS, no secret encryption in Git, SG 22/6443 open to `0.0.0.0/0`, no OIDC, no network policies. Prod: `cert-manager` + Let's Encrypt, `ExternalSecretsOperator`/`SOPS`, restrict CIDRs, add NetworkPolicies, enable audit logs.

---

## 8. Traps & how to handle

- **"You said S3 backend but code is local."** → "Good catch — `README` checklist is stale. Truth is `terraform/backend.tf:13` local for starter; `docs/limitations.md:15` explains the prod switch. I'd update the README."
- **"Why not EKS?"** → "Cost and learning signal — k3s proves I can build the control plane. EKS is the prod answer for managed HA; this repo is the IaC/GitOps/observability portfolio piece." 
- **"Where's the Docker build in CI?"** → "Not yet — image `your-dockerhub-username/fastapi-k3s:latest` is manual. Next PR would add a `docker/build-push` job on `app/**` changes."
- **"Single node isn't production."** → Agree, cite `limitations.md:7`, then pitch HA path.
- **"Grafana is HTTP."** → Agree, cite `limitations.md:19`, then `cert-manager` + OIDC plan.

---

## 9. Closing — what you'd do next

> "If I had two more iterations: (1) Harden — `cert-manager` + `ExternalSecretsOperator` + restrict SG CIDRs + ship the S3 backend. (2) Scale — multi-node k3s or EKS, image CI, Alertmanager routing, and load testing to populate the RED dashboards with real traffic."

Then offer to whiteboard `01-overview.mmd` from memory.

---

## Appendix: File → talking point

- `terraform/main.tf` — VPC/IGW/SG/EC2/AMI
- `terraform/variables.tf` — 4 vars, defaults
- `terraform/backend.tf` — local vs S3 comment
- `terraform/outputs.tf` — IPs + ssh_command
- `terraform/inventory.tmpl` — `[k3s_cluster]` + `all:vars`
- `ansible/bootstrap.yml` — 2 plays, stat gate, systemd retry, fetch+replace
- `ansible/deploy-argocd.yml` — namespace, stable manifests, 300s wait
- `kubernetes/sample-app/manifests.yaml` — Deploy/Service/Ingress/ServiceMonitor
- `kubernetes/sample-app/dashboard.yaml` — ConfigMap `grafana_dashboard: "1"`
- `kubernetes/argocd/*.yaml` — 3 Applications, Helm pins, `CreateNamespace`
- `app/main.py` — FastAPI 3 endpoints + instrumentator
- `app/Dockerfile` — `python:3.11-slim` + uvicorn
- `.github/workflows/ci.yml` — two jobs, fmt/validate/tflint/ansible-lint/plan
- `docs/getting-started.md` — 4-step clone→destroy
- `docs/limitations.md` — 6 honest gaps


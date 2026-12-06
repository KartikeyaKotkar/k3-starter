# k3s-starter

A starter for running FastAPI on a single-node k3s cluster on AWS. Terraform defines the VPC and EC2 host, Ansible installs k3s, and Argo CD reconciles the application and observability manifests.

## Verified rollout and recovery

In a local k3s drill, Argo CD synced a commit that pointed the readiness probe at a missing route. The new pod returned `404` to the kubelet while the previous pod served `200 OK` through Traefik. Reverting the commit restored a healthy rollout and scaled the faulty replica set to zero. [Recovery procedure](docs/rollout-recovery.md) · [Captured terminal output](docs/rollout-transcript.txt)

The drill covered the FastAPI workload, Traefik, and Argo CD on a disposable Ubuntu VM. AWS provisioning and the full observability stack still need end-to-end verification.

## Architecture Diagram

```mermaid
graph TD
    subgraph Provisioning ["1. Provisioning"]
        TF[Terraform] -->|AWS Provider| EC2[Ubuntu EC2 Instance]
    end

    subgraph Bootstrapping ["2. Bootstrapping"]
        EC2 -->|Ansible Playbook| K3s[k3s Single-Node Cluster]
    end

    subgraph GitOps ["3. Continuous Delivery"]
        K3s -->|Bootstrap manifests| Argo[ArgoCD]
    end

    subgraph Workloads ["4. Applications & Monitoring"]
        Argo -->|Declarative Sync| FastAPI[Sample FastAPI App]
        Argo -->|Declarative Sync| Prometheus[Prometheus & Grafana]
        Argo -->|Declarative Sync| Loki[Loki Logs Stack]
    end
```

## Run the starter

1. Follow the [AWS setup guide](docs/getting-started.md) to provision the host and install k3s. Terraform stores state locally by default.
2. Load the [versioned application image](app/README.md) onto the node before syncing the workload.
3. Use the architecture diagrams to trace [GitOps reconciliation](docs/architecture/04-gitops.mmd) and the [request path](docs/architecture/07-request-flow.mmd).

The default deployment uses one node and HTTP ingress. See the [known limitations](docs/limitations.md) for availability, TLS, and monitoring details.

# k3s-starter

A single-node Kubernetes project on AWS. Terraform provisions the EC2 host, Ansible installs k3s, and Argo CD manages a FastAPI workload and its observability stack.

## Architecture Summary

This project automates the provisioning, configuration, and management of a k3s Kubernetes cluster on AWS. The deployment pipeline follows a strict dependency order:
1. **Terraform** provisions the cloud infrastructure (VPC, Security Groups, and EC2 instances).
2. **Ansible** bootstraps the OS, configures requirements, and installs the **k3s** cluster.
3. **ArgoCD** is installed to establish the GitOps deployment framework.
4. **Workloads** (such as the sample FastAPI application) and the **Observability Stack** (Prometheus, Grafana, and Loki) are deployed and synced declaratively via ArgoCD.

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

## Deployment and recovery

On a local k3s node, Argo CD synced a release with a broken readiness probe. Kubernetes held back the new pod, the previous pod served HTTP 200 through Traefik, and a Git revert restored a healthy rollout. See the [incident write-up and captured output](docs/rollout-recovery.md).

## Run the starter

1. Follow the [AWS setup guide](docs/getting-started.md) to provision the host and install k3s. Terraform stores state locally by default.
2. Load the [versioned application image](app/README.md) onto the node before syncing the workload.
3. Use the architecture diagrams to trace [GitOps reconciliation](docs/architecture/04-gitops.mmd) and the [request path](docs/architecture/07-request-flow.mmd).

The default deployment uses one node and HTTP ingress. See the [known limitations](docs/limitations.md) for availability, TLS, and monitoring details.

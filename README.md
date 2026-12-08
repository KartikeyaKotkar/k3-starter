# k3s-starter

A hands-on lab for developers learning to deploy and troubleshoot a service on Kubernetes. Use the included FastAPI game to practice a release on a single k3s node. Change a deployment manifest in Git, watch Argo CD apply it, and check whether the new pod can serve traffic. If the rollout stalls, use Kubernetes events to diagnose it and revert the change in Git to recover.

For the AWS setup, Terraform defines the VPC and EC2 host, Ansible installs k3s, and Argo CD manages the workload and observability stack.

## Verified rollout and recovery

In a local k3s drill, Argo CD synced a commit that pointed the readiness probe at a missing route. The new pod returned `404` to the kubelet while the previous pod served `200 OK` through Traefik. Reverting the commit restored a healthy rollout and scaled the faulty replica set to zero. [Recovery procedure](docs/rollout-recovery.md) · [Captured terminal output](docs/rollout-transcript.txt)

The drill covered the FastAPI workload, Traefik, and Argo CD on a disposable Ubuntu VM. AWS provisioning and the full observability stack still need end-to-end verification.

![Saved drill output showing the readiness probe returning 404, a successful HTTP health check, and Argo CD reporting Synced and Healthy after the revert.](docs/screenshots/rollout-transcript.png)

*Browser view of the saved rollout transcript from the local k3s drill.*

## Sample workload

The FastAPI container serves a 30-second game at `/`. This browser capture shows a round played against the locally running container.

![Catch the Mouse game after three hits, with a score of 30 and 28 seconds remaining.](docs/screenshots/fastapi-game.png)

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

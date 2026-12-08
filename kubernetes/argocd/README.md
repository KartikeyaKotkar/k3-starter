# ArgoCD & GitOps

This directory contains the configuration needed to transition your cluster to a GitOps model using ArgoCD.

## Installing ArgoCD

ArgoCD is installed using an Ansible playbook that utilizes your local `kubeconfig`.

1. From the repository root, run the playbook:
   ```bash
   export KUBECONFIG="$PWD/kubeconfig"
   cd ansible
   ansible-playbook deploy-argocd.yml
   ```

2. Wait for the playbook to complete. It will automatically wait for the argocd-server Deployment to become available.

## Accessing the ArgoCD UI

1. Retrieve the initial admin password:
   ```bash
   kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
   ```
   *Note: The username is `admin`.*

2. Port-forward the ArgoCD server to your local machine:
   ```bash
   kubectl port-forward svc/argocd-server -n argocd 8080:443
   ```

3. Open your browser and navigate to `https://localhost:8080`. (Accept the self-signed certificate warning).

## Deploying via GitOps

Follow the [deployment guide](../../docs/getting-started.md#step-3-establish-gitops-argocd) to load the tagged image, install the ServiceMonitor CRD through the monitoring stack, and apply the workload Application. For a fork, update the Application’s `repoURL` first.

The FastAPI Application watches `kubernetes/sample-app` at `HEAD`. After pushing a manifest change, check both sync status and rollout health. The [recovery drill](../../docs/rollout-recovery.md) shows how a synced revision can still have an unready pod.

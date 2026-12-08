# Getting Started with k3s-starter

This guide will take you from a fresh clone of this repository to a fully functional, observable k3s cluster running on AWS.

## Prerequisites

- **AWS Account:** You need active credentials (e.g., `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`).
- **Terraform** (v1.0.0+)
- **Ansible** (v2.10+)
- **kubectl**
- **Docker** (to build your application images)

---

## Step 1: Provision Infrastructure (Terraform)

We use Terraform to spin up the VPC, networking, Security Groups, and an EC2 instance on AWS.

1. Navigate to the Terraform directory:
   ```bash
   cd terraform
   ```
2. Initialize and apply:
   ```bash
   terraform init
   terraform apply
   ```
   *Note: Terraform will automatically generate an `inventory.ini` file for Ansible upon successful completion.*

## Step 2: Bootstrap the Cluster (Ansible)

We use Ansible to connect to the new EC2 instance, install k3s, and retrieve the Kubernetes credentials.

1. Navigate to the Ansible directory:
   ```bash
   cd ../ansible
   ```
2. Check `ansible_ssh_private_key_file` in the generated inventory. If Terraform generated the key, set this inventory entry to the absolute path of `terraform/k3s-starter-key.pem`. Run the bootstrap playbook:
   ```bash
   ansible-playbook bootstrap.yml
   ```
3. Verify connection:
   ```bash
   cd ..
   export KUBECONFIG=$(pwd)/kubeconfig
   kubectl get nodes
   ```
   You should see your single k3s node in the `Ready` state.

## Step 3: Establish GitOps (ArgoCD)

To transition from manual deployments to declarative GitOps, install ArgoCD.

1. Run the deployment playbook:
   ```bash
   cd ansible
   ansible-playbook deploy-argocd.yml
   ```
2. Return to the repository root (`cd ..`) and [build and import the app image](../app/README.md) on the EC2 node. For a fork, set the FastAPI Application's `repoURL` to that fork and push the desired manifests there.
3. From the repository root, apply the observability stack and wait for its ServiceMonitor CRD before syncing the app.
   ```bash
   cd kubernetes/argocd
   kubectl apply -f observability.yaml
   kubectl wait --for=create crd/servicemonitors.monitoring.coreos.com --timeout=5m
   kubectl wait --for=condition=Established crd/servicemonitors.monitoring.coreos.com --timeout=1m
   kubectl apply -f fastapi-app.yaml
   kubectl apply -f loki.yaml
   ```

## Step 4: Verify Applications and Observability

1. **FastAPI Application:**
   Once Argo CD reports the app synced and the Deployment is available, test its health endpoint using the public IP of your EC2 instance:
   ```bash
   curl -i http://<node-public-ip>/health
   ```

2. **Grafana & Prometheus:**
   Add `grafana.local` mapped to your EC2 public IP in your local `/etc/hosts` file.
   Navigate to `http://grafana.local` and log in with `admin` / `prom-operator`. You will see dashboards for both the cluster nodes and the FastAPI sample app.

3. **Loki Logging:**
   Inside Grafana, go to the **Explore** tab, select **Loki**, and query your logs (e.g., `{app="fastapi-sample"}`).

---

## Teardown

To avoid incurring AWS charges, destroy the cluster when you are done:

```bash
cd ../../terraform   # from kubernetes/argocd
terraform destroy
```

# Kubernetes Manifests

This directory contains the Kubernetes deployment manifests for our applications.

## Deploying the Sample FastAPI App

1. Load the [application image](../app/README.md) onto the k3s node.
2. Install the ServiceMonitor CRD through the observability stack.
3. From this directory, apply the workload and wait for its rollout.

   ```bash
   export KUBECONFIG=../kubeconfig
   kubectl apply -f sample-app/manifests.yaml
   kubectl rollout status deployment/fastapi-sample
   ```

## Verification

Once deployed, wait for the pod to become ready:
```bash
kubectl get pods -l app=fastapi-sample
```

Test the ingress routing using the public IP of your EC2 node:
```bash
curl -i http://<node-public-ip>/health
```
You should receive a `200 OK` response with `{"status": "ok", "message": "Hello from k3s!"}`.

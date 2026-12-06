# Recovering a FastAPI rollout from Git

## Observed run · 6 December 2026

A disposable Ubuntu VM ran k3s v1.34.3+k3s1, its bundled Traefik ingress, and Argo CD v3.2.2. I built the FastAPI container from project revision `1dc9537`, imported it into the node, and verified the running image ID against the build. Argo CD watched a private Git repository inside the VM containing the starter's sample-app manifests. The revisions below belong to that temporary repository.

| Drill revision | Kubernetes observation | Request through Traefik |
| --- | --- | --- |
| Baseline `3e1f04a` | One ready pod | First request returned 503 during startup. A retry two seconds later returned 200. |
| Fault `bff44e3` | Argo CD reported Synced. The rollout check timed out after 45 seconds. The new replica set had zero ready pods and the original had one. | The host-side request and the check at the end of the timeout both returned 200. |
| Revert `2c9fc79` | Argo CD reported Synced and Healthy. The faulty replica set scaled to zero. | The health endpoint returned 200 with `{"status":"ok","message":"Hello from k3s!"}`. |

The kubelet event identified the cause: `Readiness probe failed: HTTP probe failed with statuscode: 404`. The fault commit pointed the probe at a route the app did not serve. The Deployment retained the ready replica during the rolling update, which explains why an ingress-only check missed the failed release. Reverting the probe path restored the original pod template. The run sampled individual HTTP responses and exercised the workload locally. AWS provisioning and the Grafana/Loki stack were outside this run.

[Captured cluster and HTTP output](rollout-transcript.txt)

## Repeat the exercise

Use a disposable single-node k3s cluster and a drill branch in a repository Argo CD can read. Set the sample Application's `repoURL` and `targetRevision` to that repository and branch. Use the checked-in `kubernetes/sample-app` path, automated sync, and self-heal. Load the [tagged image](../app/README.md) onto the node and install the ServiceMonitor CRD before applying the Application. The AWS setup guide installs Argo CD and obtains the CRD through kube-prometheus-stack. The isolated exercise used the upstream ServiceMonitor CRD directly.

1. Set `INGRESS_URL` to the node's HTTP ingress URL. Confirm that Argo CD has synced the baseline revision, then check both the Deployment and the external request path.

   ```bash
   kubectl -n argocd get application fastapi-sample-app
   kubectl rollout status deployment/fastapi-sample --timeout=4m
   curl -i --fail "$INGRESS_URL/health"
   ```

2. In `kubernetes/sample-app/manifests.yaml`, change only `readinessProbe.httpGet.path` from `/health` to `/unready-demo`. Commit the edit on the drill branch and push it. Record its SHA. Leave the liveness probe at `/health` so the two probes answer different questions.

3. Wait for Argo CD to report the fault commit under `.status.sync.revision`. Compare the replica sets, kubelet events, and the client-visible response.

   ```bash
   kubectl -n argocd get application fastapi-sample-app -o jsonpath='{.status.sync.revision}{" "}{.status.sync.status}{"\n"}'
   kubectl rollout status deployment/fastapi-sample --timeout=45s
   kubectl get rs -l app=fastapi-sample
   kubectl get events --field-selector=reason=Unhealthy
   curl -i --fail "$INGRESS_URL/health"
   ```

4. Revert the fault in Git. After Argo CD syncs the revert SHA, repeat the rollout and ingress checks. A successful recovery has one ready replica on the original pod template and zero desired replicas on the faulty one.

   ```bash
   git revert --no-edit "$FAULT_SHA"
   git push
   ```

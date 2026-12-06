# FastAPI sample image

The starter uses a node-local image tagged with the application source revision. From the repository root, build for the amd64 EC2 node and stream the image into k3s. Set `K3S_HOST` to your node's SSH destination and configure SSH to use the same identity as Ansible.

```bash
image=localhost/k3-starter-fastapi:1dc9537
docker build --platform linux/amd64 -t "$image" app/
set -o pipefail
docker save "$image" | ssh "$K3S_HOST" sudo k3s ctr images import -
ssh "$K3S_HOST" sudo k3s ctr images ls -q | grep -Fx "$image"
```

The checked-in Deployment uses this image with `IfNotPresent`. Import it on every schedulable node, including replacement nodes. For a new app release, build with a fresh source revision tag and update the Deployment in Git. For registry delivery, push the image to a registry accessible to the cluster and commit its pullable digest to the Deployment.

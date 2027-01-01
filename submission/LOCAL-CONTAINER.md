# Local container profile

Run ModelVerse as a single-operator service on your machine. The published port uses localhost. Keep the app off public proxies, shared application networks, and tunnels. The default configuration uses recorded replay without inference credentials or external discovery.

## Build and launch

Use Docker Engine 28 or later for the localhost port-mapping boundary. Build from the candidate checkout. The image pins official base image digests, uses locked Python packages, and verifies the Irys bundle checksum during build.

    docker build -t modelverse:local .
    docker volume create modelverse-state
    docker run --rm --name modelverse --read-only --tmpfs /tmp:rw,nosuid,nodev,mode=1777 --mount type=volume,source=modelverse-state,target=/var/lib/modelverse --publish 127.0.0.1:8765:8765 modelverse:local

Open http://127.0.0.1:8765. The /health endpoint checks liveness and /ready checks the installed Blackboard runtime. For optional live local inference, add --env-file .env before the image name and explicitly authorize the specific run in the product. Keep the environment file outside the image layers and Git.

Run docker stop modelverse from another shell. The named volume persists application and Blackboard records. Use a fresh volume for a release trial and preserve the original volume and source revision for rollback. [Backup and handoff](../HANDOFF.md)

This developer host lacks Docker Engine and a Linux runtime. Runtime qualification for the container depends on the GitHub Actions job for the exact candidate. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)

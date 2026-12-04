# Single-node Docker Compose deployment

This is the simplest supported container deployment for the optional PrefetchGuard Collector. It is intended for a single host and one trust domain. It does not provide production OIDC identity administration, multi-host high availability, TLS termination, or a public reverse proxy.

## Requirements

- Docker Engine with the Docker Compose v2 plugin.
- A host able to build the Collector image (the first build downloads Python build/runtime dependencies).
- No host Python, Node.js, npm, or editable package installation is required to run the service.
- The optional smoke-test script additionally uses host Python 3 and curl to assemble and verify its synthetic request.

## Configure and start

From the repository root:

~~~sh
cp deploy/compose/.env.example deploy/compose/.env
~~~

Replace PREFETCHGUARD_API_TOKEN in that file with a unique, high-entropy secret. Keep the file private; it is ignored by Git. Do not reuse a production identity-provider credential.

Start the service:

~~~sh
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml up -d --build
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml ps
~~~

The API is published only on 127.0.0.1 by default. It is not reachable from other machines. To change the host port, edit PREFETCHGUARD_PORT; do not change the loopback bind unless you have separately designed and secured the network boundary.

Check readiness and logs:

~~~sh
curl --fail http://127.0.0.1:8000/readyz
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml logs --tail=100 collector
~~~

The Compose health check uses /readyz, which checks storage readiness. The image's own Docker health check is only a liveness check; Compose intentionally overrides it.

## Data and backup

The named volume stores /data/events.sqlite3. Recreating the container does not remove this volume.

Create a consistent SQLite online backup while the Collector is running. First create the destination directory, then use the verified host-side exporter:

~~~sh
mkdir -p ./backups
python3 scripts/compose/backup.py --output ./backups/prefetchguard-$(date -u +%Y%m%dT%H%M%SZ).sqlite3
~~~

The exporter uses SQLite's online backup API, verifies the exact copied file read-only, refuses to overwrite an existing destination, and emits a JSON report with integrity, SHA-256, size, page count, and SQLite user version. Store backups outside the host running the Collector and apply the data classification, encryption, access-control, and retention requirements of your deployment. A local backup on the same disk is not disaster recovery.

To restore a verified backup, run the guarded helper from the repository root:

~~~sh
python3 scripts/compose/restore.py --input ./backups/prefetchguard-20261203T120000Z.sqlite3
~~~

The helper verifies the input file before stopping the Collector, stops only that Compose service, and runs a one-off Collector container with the backup mounted read-only. Before replacing the live database it creates and integrity-checks a uniquely named pre-restore snapshot inside the data volume. It stages and verifies the replacement database before publication, attempts to restore the previous database file if publication fails, and attempts to restart the Collector after both successful and failed restore attempts. The JSON result reports the input digest and retained rollback snapshot path. Keep that snapshot until the operator verifies application data and accepts the recovery; manage its retention and off-host copy under your deployment policy.

After restore, check readiness and inspect the expected records:

~~~sh
curl --fail http://127.0.0.1:8000/readyz
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml logs --tail=100 collector
~~~

This is a guarded single-node local restore workflow, not target-filesystem fault qualification, off-host disaster recovery, or evidence of an RPO/RTO objective. Deployment-owner recovery qualification remains separately gated in [issue #272](https://github.com/mojtaba-arvin/prefetchguard/issues/272).

### Verified backup export

The repository includes a host-side helper that performs the SQLite online backup against the running Collector, copies the temporary snapshot out of the named volume, opens the exact copied file read-only, runs `PRAGMA integrity_check`, and only then atomically publishes it at the requested destination.

From the repository root, after configuring `deploy/compose/.env`:

~~~sh
python3 scripts/compose/backup.py --output ./backups/prefetchguard-$(date -u +%Y%m%dT%H%M%SZ).sqlite3
~~~

Create the destination directory first. The helper refuses to overwrite an existing destination, gives the exported file owner-only permissions, emits a JSON report containing the path, byte size, page count, SQLite user version, integrity result, and SHA-256 digest, and removes its temporary in-volume snapshot when Docker remains reachable. It does not stop or restart the Collector or modify the source database. Keep the output outside the host and apply the deployment's encryption, access-control, retention, and off-host storage policy.

A successful integrity check proves only that the copied SQLite file is structurally readable at export time. It does not prove that the backup can be restored into the target deployment, that the target filesystem survives faults, or that any RPO/RTO objective is met. Continue to retain and test restores under the operator recovery procedure above.

## Upgrade and lifecycle

For a published, version-pinned Collector image and digest-based rollback, see [Collector OCI image usage](../../services/collector/IMAGE.md).

Pull/rebuild and recreate the container after reviewing the release notes:

~~~sh
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml up -d --build
~~~

Stop the service without deleting data:

~~~sh
docker compose --env-file deploy/compose/.env -f deploy/compose/compose.yaml down
~~~

To permanently remove the named data volume, use down -v only after exporting and verifying all required data. This permanently deletes the local collector database.

## Security and product boundaries

- The shared environment bearer token maps all requests to the fixed local tenant. It is suitable only for a single-trust-domain local deployment; it is not per-user identity, multi-tenant RBAC, or an account system.
- The API has no public listener in this Compose file. If remote access is needed, configure a separately managed TLS/authentication/network boundary and review the threat model first.
- The root filesystem is read-only, the process runs as the image's non-root UID, all Linux capabilities are dropped, privilege escalation is disabled, and only the data volume and bounded temporary filesystem are writable.
- SQLite is a single-node storage choice. Do not share this volume across hosts or replicas. For an HA-capable deployment, follow the PostgreSQL architecture and target-qualification documentation; synthetic conformance tests do not qualify a real deployment.
- The Collector stores decision metadata only. Do not send prompts, documents, embeddings, tool arguments, customer payloads, or secrets as event metadata.
- The dashboard remains optional; enable its production-serving profile only when needed. The Python development proxy is not used by the production container.

## Smoke test

With Docker Compose and curl installed, set a disposable test token and run:

~~~sh
PREFETCHGUARD_API_TOKEN='compose-smoke-test-token' bash scripts/compose/smoke-test.sh
~~~

The script creates a uniquely named temporary Compose project, submits only the repository's synthetic valid decision fixture, recreates the container to check persistence, and removes its temporary volume on exit. It does not use or modify your normal Compose project or data volume.

## Optional production dashboard

The read-only dashboard can be enabled without changing the default Collector-only installation. From the repository root, build and start both services:

~~~sh
docker compose --profile dashboard --env-file deploy/compose/.env -f deploy/compose/compose.yaml up -d --build
~~~

Open `http://127.0.0.1:8080`, enter the same local bearer token in the dashboard, and connect. To use another host port, set `PREFETCHGUARD_DASHBOARD_PORT`. The dashboard is published only on loopback. Its unprivileged Node.js container serves an allowlisted set of static browser assets and proxies only `GET /v1/events` over the private Collector network. The dashboard also joins a separate edge network so its loopback-published port is reachable from the host; the Collector is not attached to that edge network. Other `/v1/` paths are denied, and non-GET requests to the events route receive 405. The Collector remains separately published only on loopback; the dashboard does not widen its listener.

The browser supplies the bearer token at request time. The image, static files, build arguments, and Nginx configuration contain no credential. The proxy forwards the Authorization header only to the Collector and does not log request headers or credentials. Upstream responses are capped at 2 MiB and requests have a five-second timeout; oversized or unavailable upstream responses fail with a generic 502. The dashboard container runs as the unprivileged `node` user with a read-only root filesystem, dropped capabilities, no-new-privileges, and bounded temporary filesystems. It has bounded upstream connect/read/write timeouts and emits a generic 502 if the Collector is unavailable.

The dashboard is an optional read-only convenience for a single-trust-domain local deployment. It does not provide TLS, user identity, RBAC, public ingress, a production identity provider, or a penetration-test result. Keep both host ports loopback-only unless you independently design and secure a remote access boundary. Collector-only startup remains unchanged when the dashboard profile is not enabled.

Stop both services without deleting the data volume:

~~~sh
docker compose --profile dashboard --env-file deploy/compose/.env -f deploy/compose/compose.yaml down
~~~

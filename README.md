# refund-desk

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A small refunds platform wired like a payments back-office, run entirely locally (LocalStack for AWS, kind for Kubernetes).

## Architecture

```text
React UI ──> Flask API ──> DynamoDB (refund + idempotency record, one transaction)
                │
                └──> Step Functions: validate amount ─> mark PROCESSING (conditional write)
                          ─> SQS payments queue (waitForTaskToken, timeout) ─> Kotlin worker ─> SendTaskSuccess
                          (any failure/timeout ─> FAILED;  poison messages redrive to a DLQ after 3 receives)
```

## What's inside

- **API (`api/app.py`, Python/Flask)** - `POST /refunds` requires an `Idempotency-Key`: the key record and the refund are created in one DynamoDB transaction, so a retry returns the original refund (200), and reusing a key with a different body returns 409. Input is type-checked. The refund id doubles as the Step Functions execution name.
- **Workflow (`workflow/refund.asl.json`)** - amount policy choice (>0 and <= $1,000, else REJECTED), conditional `REQUESTED -> PROCESSING`, then an SQS `waitForTaskToken` hand-off with a timeout so a worker outage ends in FAILED rather than hanging.
- **Worker (`worker/`, Kotlin, AWS SDK v2)** - long-polls the payments queue, applies a stand-in processor rule (amounts ending in 13 cents are DECLINED), conditionally updates DynamoDB (redelivery-safe), acks the task token, deletes the message. Unit-tested with kotlin.test; built with Gradle in Docker.
- **UI (`web/`, React + TypeScript)** - request form with client-side validation, a polled status table, inputs locked while a request is in flight (an earlier version cleared the form after the response and lost a quickly typed next entry; the Playwright test caught it).
- **Swift client (`ios-client/`, Swift Package, async/await)** - `RefundClient` for iOS/macOS: Codable models, caller-supplied Idempotency-Key, `awaitTerminal` polling with a timeout; 4 XCTest cases against a stubbed `URLProtocol` (`swift test`). Not run against the live API and there is no app UI.
- **Kubernetes (`k8s/api.yaml`)** - 2-replica Deployment + Service, readiness/liveness on `/healthz`, non-root, read-only root filesystem, dropped capabilities.

## Tests
`pytest` (needs LocalStack on :4566, the built worker jar, Docker/kind for the K8s test): happy path -> SETTLED, decline recorded, out-of-policy REJECTED with nothing queued, idempotent replay/conflict with exactly one workflow run, worker outage -> FAILED by timeout, and the API deployed to a kind cluster completing a refund through the Service. `web/`: `npx playwright test` drives the real UI against the full local stack.

```sh
docker compose up -d
(cd worker && docker run --rm -v "$PWD":/home/gradle/project -w /home/gradle/project gradle:8.10-jdk17 gradle test shadowJar)
python -m venv .venv && .venv/bin/pip install flask boto3 pytest requests gunicorn && .venv/bin/pytest
```

## Scope and limits
Local only; no real money, processor or AWS account, and the payment "processor" is a toy rule. No ECS deployment (the API runs in kind), no auth, no pagination, no on-call or production history. The dispute/chargeback side of "disputes" is not modelled - this is the refund flow.

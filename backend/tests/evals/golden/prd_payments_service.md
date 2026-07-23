# Payments Service — Design Doc (v0.4)

## Overview

The Payments Service is a new internal API that brokers card transactions
between the web frontend and Stripe. It exposes two endpoints: `POST
/charge` (authenticated) and `GET /receipt/{id}` (authenticated). It
stores receipts in a Postgres database and publishes events to an SQS
queue for downstream reconciliation.

## Components

- **Payments API** — FastAPI service, deployed to ECS Fargate.
- **Receipts DB** — Postgres 14, AWS RDS.
- **Event Queue** — AWS SQS, consumed by the Ledger worker.
- **Stripe Client** — official Stripe SDK, outbound HTTPS.
- **Admin Console** — internal React app, shares the same DB.

## Authentication & Authorization

All endpoints require a bearer token issued by our Auth Service. Tokens
are validated in a FastAPI dependency. The GET /receipt/{id} endpoint
returns the receipt if the token is valid; no additional check ties the
receipt's owner to the caller. The admin console uses a shared service
account to read all receipts.

## Data Handling

Card numbers are never stored; only the Stripe token and the last four
digits are persisted. Receipts include customer email addresses and
shipping addresses. Database columns are not encrypted at rest beyond the
RDS default. Logs include the full request body for debugging, which
captures the email and the last four digits.

## Secrets

The Stripe secret key is read from an environment variable at process
start and reused for the lifetime of the container. The same key is also
used by the admin console during the monthly reconciliation job.

## Deployment

ECS tasks run as a single IAM role that grants read/write on the
Receipts DB, send on SQS, and `*` on the ops S3 bucket. The tasks are
attached to a security group that allows inbound on port 443 from the
public ALB.

## Observability

The service emits request logs to CloudWatch. There is no separate audit
log for privileged operations or admin-console access. No alerting is
configured.

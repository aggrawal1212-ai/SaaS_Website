# P7 Provider Integration Fixtures

This document records small direct-upload provider event fixtures that can be used in local tests, API clients, or webhook gateway adapters before enabling real S3/GCS/CDN media workflows.

## Generic internal event

```json
{
  "session_id": "<direct-upload-session-uuid>",
  "event_id": "evt-local-001",
  "event_type": "ObjectCreated",
  "storage_path": "tenants/<tenant-id>/private/direct/example/report.pdf",
  "size_bytes": 12345,
  "checksum": "optional-etag",
  "scan_status": "clean",
  "scan_engine": "local-fixture"
}
```

## AWS S3 ObjectCreated event

```json
{
  "Records": [
    {
      "eventName": "ObjectCreated:Put",
      "eventID": "evt-s3-001",
      "s3": {
        "bucket": {"name": "example-media-bucket"},
        "object": {
          "key": "tenants/<tenant-id>/private/direct/example/report.pdf",
          "size": 12345,
          "eTag": "optional-etag"
        }
      }
    }
  ]
}
```

## AWS SNS-wrapped S3 event

```json
{
  "Type": "Notification",
  "TopicArn": "arn:aws:sns:ap-south-1:123456789012:media-events",
  "Message": "{\"Records\":[{\"eventName\":\"ObjectCreated:Put\",\"eventID\":\"evt-sns-s3-001\",\"s3\":{\"bucket\":{\"name\":\"example-media-bucket\"},\"object\":{\"key\":\"tenants/<tenant-id>/private/direct/example/report.pdf\",\"size\":12345,\"eTag\":\"optional-etag\"}}}]}"
}
```

If `MEDIA_DIRECT_UPLOAD_AWS_SNS_TOPIC_ARNS` is configured, `TopicArn` must match one of the comma-separated values.

## GCS finalize event

```json
{
  "kind": "storage#object",
  "bucket": "example-media-bucket",
  "name": "tenants/<tenant-id>/private/direct/example/report.pdf",
  "size": "12345",
  "md5Hash": "optional-md5"
}
```

## GCS Pub/Sub push envelope

The `message.data` value must be base64-encoded JSON matching the GCS finalize payload above.

```json
{
  "message": {
    "messageId": "pubsub-001",
    "data": "<base64-json>"
  },
  "subscription": "projects/example/subscriptions/media-finalize"
}
```

## Optional HMAC signature header

When `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED=1` and `MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET` is set, send either header:

```text
X-Media-Signature: sha256=<hex-hmac-sha256-of-raw-request-body>
```

or

```text
X-Media-Webhook-Signature: sha256=<hex-hmac-sha256-of-raw-request-body>
```

Set `MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED=1` only after the gateway is sending valid signatures.

## Replay workflow

Failed or received events are stored in `DirectUploadProviderEventLog`. Admins can replay through:

```text
POST /api/v1/documents/direct-uploads/provider-event-logs/
{"event_log_id": "<event-log-uuid>"}
```

or locally:

```bash
python manage.py replay_direct_upload_provider_event <event-log-uuid> --settings=config.settings.local_sqlite
```

## Operational dashboards

Useful endpoints:

```text
GET /api/v1/documents/direct-uploads/provider-event-logs/
GET /api/v1/documents/governance-sla/
GET /api/v1/documents/governance-sla/?format=csv
GET /api/v1/documents/audit-report/deliveries/
POST /api/v1/documents/audit-report/deliveries/
```

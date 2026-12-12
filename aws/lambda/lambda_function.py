
import base64
import gzip
import json
import logging
import os
import re
import time
import uuid
import hashlib

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

sns = boto3.client("sns")
dynamodb = boto3.client("dynamodb")
s3 = boto3.client("s3")

S3_BUCKET_NAME = (os.environ.get("S3_BUCKET_NAME") or "").strip()

SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN")
COOLDOWN_TABLE_NAME = os.environ.get("COOLDOWN_TABLE_NAME")

# Keep in sync with app/notification_settings.py.
NOTIFICATION_SETTINGS_KEY = os.environ.get(
    "NOTIFICATION_SETTINGS_KEY", "__config__#alert_notifications"
)

COOLDOWN_SECONDS = 900  # 15 minutes



def notifications_enabled():
    """Return the persisted global alert-notification setting.

    The setting lives in the existing DynamoDB cooldown table, so it is shared
    with the FastAPI dashboard. Missing configuration defaults to ON to keep
    existing installations working. A read failure also defaults to ON rather
    than silently dropping alerts; the failure is logged for operators.
    """

    if not COOLDOWN_TABLE_NAME:
        logger.warning(
            "COOLDOWN_TABLE_NAME is missing; notification setting defaults to ON"
        )
        return True

    try:
        response = dynamodb.get_item(
            TableName=COOLDOWN_TABLE_NAME,
            Key={"alert_key": {"S": NOTIFICATION_SETTINGS_KEY}},
            ConsistentRead=True,
        )
    except Exception:
        logger.exception(
            "Could not read notification setting; defaulting to ON"
        )
        return True

    item = response.get("Item") or {}
    if not item:
        return True

    raw = item.get("enabled")
    if not isinstance(raw, dict):
        return True

    if "BOOL" in raw:
        return bool(raw["BOOL"])

    if "S" in raw:
        return str(raw["S"]).strip().lower() in {"true", "1", "yes", "on"}

    return True


def claim_alert_window(alert_key):
    """Reserve an alert slot without marking it as sent."""

    now = int(time.time())
    reservation_token = uuid.uuid4().hex
    reservation_until = now + 120

    try:
        dynamodb.update_item(
            TableName=COOLDOWN_TABLE_NAME,
            Key={"alert_key": {"S": alert_key}},
            UpdateExpression=(
                "SET pending_token = :token, "
                "pending_until = :pending, "
                "expires_at = :expiry"
            ),
            ConditionExpression=(
                "(attribute_not_exists(last_sent_at) "
                "OR last_sent_at <= :cutoff) "
                "AND "
                "(attribute_not_exists(pending_until) "
                "OR pending_until <= :now)"
            ),
            ExpressionAttributeValues={
                ":token": {"S": reservation_token},
                ":pending": {"N": str(reservation_until)},
                ":expiry": {"N": str(reservation_until)},
                ":now": {"N": str(now)},
                ":cutoff": {
                    "N": str(now - COOLDOWN_SECONDS)
                }
            }
        )

        return reservation_token

    except dynamodb.exceptions.ConditionalCheckFailedException:
        logger.info("Alert suppressed by cooldown or active reservation: %s", alert_key)
        return None

    except Exception:
        logger.exception("Could not reserve DynamoDB alert window")
        raise


def mark_alert_sent(alert_key, reservation_token):
    """Start the 15-minute cooldown after successful SNS publishing."""

    now = int(time.time())

    dynamodb.update_item(
        TableName=COOLDOWN_TABLE_NAME,
        Key={"alert_key": {"S": alert_key}},
        UpdateExpression=(
            "SET last_sent_at = :now, expires_at = :expiry "
            "REMOVE pending_token, pending_until"
        ),
        ConditionExpression="pending_token = :token",
        ExpressionAttributeValues={
            ":now": {"N": str(now)},
            ":expiry": {"N": str(now + COOLDOWN_SECONDS)},
            ":token": {"S": reservation_token}
        }
    )

    logger.info("15-minute alert cooldown started: %s", alert_key)


def release_alert_window(alert_key, reservation_token):
    """Release our reservation if SNS publishing fails."""

    try:
        dynamodb.update_item(
            TableName=COOLDOWN_TABLE_NAME,
            Key={"alert_key": {"S": alert_key}},
            UpdateExpression=(
                "SET expires_at = :expiry "
                "REMOVE pending_token, pending_until"
            ),
            ConditionExpression="pending_token = :token",
            ExpressionAttributeValues={
                ":token": {"S": reservation_token},
                ":expiry": {"N": str(int(time.time()) + 60)}
            }
        )

        logger.info("Released failed alert reservation: %s", alert_key)

    except dynamodb.exceptions.ConditionalCheckFailedException:
        logger.warning("Reservation already expired or replaced: %s", alert_key)

    except Exception:
        logger.exception("Could not release alert reservation: %s", alert_key)

def archive_log_batch(payload, result):
    """Archive a CloudWatch Logs batch using a deterministic S3 key."""

    if not S3_BUCKET_NAME:
        raise ValueError("S3_BUCKET_NAME environment variable is missing")

    log_events = payload.get("logEvents", [])

    # Build a stable identity for this exact batch.
    batch_identity = {
        "log_group": payload.get("logGroup"),
        "log_stream": payload.get("logStream"),
        "events": sorted(
            log_events,
            key=lambda event: str(event.get("id", ""))
        )
    }

    identity_json = json.dumps(
        batch_identity,
        sort_keys=True,
        separators=(",", ":")
    )

    batch_hash = hashlib.sha256(
        identity_json.encode("utf-8")
    ).hexdigest()

    archive = {
        "processed_at": result["processed_at"],
        "log_group": result["log_group"],
        "log_stream": result["log_stream"],
        "total_events": result["total_events"],
        "log_events": log_events
    }

    # Same batch always produces the same S3 object key.
    object_key = f"cloudwatch/batches/batch-{batch_hash}.json"

    s3.put_object(
        Bucket=S3_BUCKET_NAME,
        Key=object_key,
        Body=json.dumps(archive).encode("utf-8"),
        ContentType="application/json"
    )

    logger.info("Archived log batch to S3: %s", object_key)

    return object_key


def lambda_handler(event, context):
    """Process CloudWatch Logs batches and send cooldown-controlled SNS alerts."""

    encoded_data = event["awslogs"]["data"]
    compressed_data = base64.b64decode(encoded_data)
    uncompressed_data = gzip.decompress(compressed_data)
    payload = json.loads(uncompressed_data)

    message_type = payload.get("messageType")

    if message_type == "CONTROL_MESSAGE":
        logger.info("CloudWatch control message received")
        return {"status": "CONTROL_MESSAGE"}

    log_events = payload.get("logEvents", [])
    error_count = 0
    critical_count = 0

    for log_event in log_events:
        message = str(log_event.get("message", ""))

        try:
            parsed = json.loads(message)
            if not isinstance(parsed, dict):
                parsed = {"message": message}
        except json.JSONDecodeError:
            parsed = {"message": message}

        level = str(
            parsed.get("level")
            or parsed.get("severity")
            or parsed.get("log_level")
            or ""
        ).upper()

        if not level:
            searchable_text = message.upper()

            if re.search(r"\bCRITICAL\b", searchable_text):
                level = "CRITICAL"
            elif re.search(r"\bERROR\b", searchable_text):
                level = "ERROR"

        if level == "CRITICAL":
            critical_count += 1
        elif level == "ERROR":
            error_count += 1

    result = {
        "processed_at": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        ),
        "log_group": payload.get("logGroup"),
        "log_stream": payload.get("logStream"),
        "total_events": len(log_events),
        "error_count": error_count,
        "critical_count": critical_count,
    }

    logger.info("Processed batch: %s", json.dumps(result))

    try:
        archive_log_batch(payload, result)
    except Exception:
        logger.exception("Failed to archive log batch to S3")
        raise

    if error_count > 0 or critical_count > 0:

        if not notifications_enabled():
            logger.info(
                "Alert notifications are OFF; SNS suppressed for %s#%s "
                "(batch still archived and processed)",
                result["log_group"],
                result["log_stream"],
            )
            return result

        if not SNS_TOPIC_ARN or not COOLDOWN_TABLE_NAME:
            logger.error("SNS_TOPIC_ARN or COOLDOWN_TABLE_NAME is missing")
            return result

        severity = "CRITICAL" if critical_count > 0 else "ERROR"

        alert_key = (
            f"{result['log_group']}#"
            f"{result['log_stream']}#"
            f"{severity}"
        )


        reservation_token = claim_alert_window(alert_key)

        if not reservation_token:
            return result

        message = {
            "alert": "Log anomaly detected",
            "severity": severity,
            "log_group": result["log_group"],
            "log_stream": result["log_stream"],
            "total_events": result["total_events"],
            "error_count": error_count,
            "critical_count": critical_count,
            "processed_at": result["processed_at"],
            "cooldown_seconds": COOLDOWN_SECONDS,
        }

        try:
            sns.publish(
                TopicArn=SNS_TOPIC_ARN,
                Subject=f"Real-Time Log Monitor - {severity}",
                Message=json.dumps(message, indent=2),
            )

            logger.info("SNS alert published successfully")

            mark_alert_sent(alert_key, reservation_token)

        except Exception:
            logger.exception("SNS publishing or cooldown update failed")
            release_alert_window(alert_key, reservation_token)
            raise

    return result

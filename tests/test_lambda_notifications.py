"""Lambda notification-setting and archival behaviour tests."""

from __future__ import annotations

import base64
import gzip
import importlib.util
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

LAMBDA_PATH = (
    Path(__file__).resolve().parent.parent / "aws" / "lambda" / "lambda_function.py"
)


@pytest.fixture
def lambda_module(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    spec = importlib.util.spec_from_file_location("pulselog_lambda", LAMBDA_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    module.S3_BUCKET_NAME = "test-log-bucket"
    module.SNS_TOPIC_ARN = "arn:aws:sns:ap-south-1:123456789012:alerts"
    module.COOLDOWN_TABLE_NAME = "test-cooldown-table"
    module.s3 = MagicMock()
    module.sns = MagicMock()
    module.dynamodb = MagicMock()
    module.dynamodb.get_item.return_value = {}
    return module


def _event(level: str = "ERROR") -> dict:
    payload = {
        "messageType": "DATA_MESSAGE",
        "logGroup": "/real-time-log-monitor/ec2",
        "logStream": "app",
        "logEvents": [
            {
                "id": "event-1",
                "timestamp": 1767225600000,
                "message": json.dumps({"level": level, "message": "boom"}),
            }
        ],
    }
    compressed = gzip.compress(json.dumps(payload).encode("utf-8"))
    return {"awslogs": {"data": base64.b64encode(compressed).decode("utf-8")}}


def test_missing_setting_defaults_to_on_and_archives(lambda_module):
    result = lambda_module.lambda_handler(_event(), None)

    assert result["error_count"] == 1
    lambda_module.s3.put_object.assert_called_once()
    lambda_module.sns.publish.assert_called_once()
    # claim + mark
    assert lambda_module.dynamodb.update_item.call_count == 2


def test_setting_off_suppresses_sns_but_still_archives(lambda_module):
    lambda_module.dynamodb.get_item.return_value = {
        "Item": {"enabled": {"BOOL": False}}
    }

    result = lambda_module.lambda_handler(_event("CRITICAL"), None)

    assert result["critical_count"] == 1
    lambda_module.s3.put_object.assert_called_once()
    lambda_module.sns.publish.assert_not_called()
    # No cooldown reservation should be consumed while notifications are OFF.
    lambda_module.dynamodb.update_item.assert_not_called()


def test_setting_on_publishes_sns(lambda_module):
    lambda_module.dynamodb.get_item.return_value = {
        "Item": {"enabled": {"BOOL": True}}
    }

    lambda_module.lambda_handler(_event(), None)

    lambda_module.s3.put_object.assert_called_once()
    lambda_module.sns.publish.assert_called_once()


def test_setting_read_failure_defaults_to_on(lambda_module):
    lambda_module.dynamodb.get_item.side_effect = Exception("dynamodb unavailable")

    lambda_module.lambda_handler(_event(), None)

    lambda_module.sns.publish.assert_called_once()


def test_existing_cooldown_still_suppresses_duplicate_sns(
    lambda_module, monkeypatch
):
    monkeypatch.setattr(lambda_module, "claim_alert_window", lambda _key: None)

    lambda_module.lambda_handler(_event(), None)

    lambda_module.s3.put_object.assert_called_once()
    lambda_module.sns.publish.assert_not_called()

import json
import pytest

from src.redemption_pipeline import load_redemption_json


def write_payload(tmp_path, payload):
    path = tmp_path / "redemptions.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def valid_payload():
    return {
        "member_id": "223457",
        "feed_date": "20240115",
        "redemptions": [{
            "txn_id": "RX1", "txn_date": "20240110",
            "partner": "AeroLink", "miles_redeemed": 12000,
            "status": "COMPLETED"
        }]
    }


def test_valid_redemption_payload(tmp_path):
    path = write_payload(tmp_path, valid_payload())
    assert load_redemption_json(path)["member_id"] == "223457"


def test_invalid_feed_date_rejected(tmp_path):
    payload = valid_payload()
    payload["feed_date"] = "20241340"
    with pytest.raises(ValueError, match="feed_date"):
        load_redemption_json(write_payload(tmp_path, payload))


def test_invalid_transaction_date_rejected(tmp_path):
    payload = valid_payload()
    payload["redemptions"][0]["txn_date"] = "20240231"
    with pytest.raises(ValueError, match="txn_date"):
        load_redemption_json(write_payload(tmp_path, payload))


def test_negative_miles_rejected(tmp_path):
    payload = valid_payload()
    payload["redemptions"][0]["miles_redeemed"] = -1
    with pytest.raises(ValueError, match="non-negative"):
        load_redemption_json(write_payload(tmp_path, payload))


def test_duplicate_transaction_id_rejected(tmp_path):
    payload = valid_payload()
    payload["redemptions"].append(payload["redemptions"][0].copy())
    with pytest.raises(ValueError, match="Duplicate transaction"):
        load_redemption_json(write_payload(tmp_path, payload))



def test_transaction_date_after_feed_date_is_rejected(tmp_path):
    payload = valid_payload()
    payload["redemptions"][0]["txn_date"] = "20240120"
    with pytest.raises(ValueError, match="later than feed_date"):
        load_redemption_json(write_payload(tmp_path, payload))

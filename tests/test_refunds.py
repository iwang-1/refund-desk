import json, time
from conftest import build_infra, wait_status
from api.app import create_app


def post(client, key, **body):
    return client.post("/refunds", json=body, headers={"Idempotency-Key": key})


def test_happy_path_settles_through_step_functions_and_kotlin_worker(stack):
    _, c = stack
    r = post(c, "k-happy", order_id="o-1", amount_cents=2500)
    assert r.status_code == 201 and r.get_json()["status"] == "REQUESTED"
    assert wait_status(c, r.get_json()["id"], {"SETTLED", "DECLINED", "FAILED"}) == "SETTLED"


def test_processor_decline_is_recorded(stack):
    _, c = stack
    rid = post(c, "k-decl", order_id="o-2", amount_cents=2013).get_json()["id"]
    assert wait_status(c, rid, {"SETTLED", "DECLINED", "FAILED"}) == "DECLINED"


def test_out_of_policy_amount_is_rejected_without_reaching_payments(stack):
    infra, c = stack
    rid = post(c, "k-big", order_id="o-3", amount_cents=500000).get_json()["id"]
    assert wait_status(c, rid, {"REJECTED", "SETTLED", "FAILED"}) == "REJECTED"
    assert infra["sqs"].get_queue_attributes(QueueUrl=infra["queue"], AttributeNames=["All"])["Attributes"]["ApproximateNumberOfMessages"] == "0"


def test_idempotency_replay_and_conflict(stack):
    infra, c = stack
    a = post(c, "k-idem", order_id="o-4", amount_cents=1000)
    b = post(c, "k-idem", order_id="o-4", amount_cents=1000)
    assert (a.status_code, b.status_code) == (201, 200) and a.get_json()["id"] == b.get_json()["id"]
    assert post(c, "k-idem", order_id="o-4", amount_cents=9999).status_code == 409
    assert len(infra["sfn"].list_executions(stateMachineArn=infra["sm"])["executions"]) == 1       # one workflow run, not two
    assert c.post("/refunds", json={"order_id": "x", "amount_cents": 1}).status_code == 400         # missing key
    assert post(c, "k-bad", order_id="o", amount_cents="12").status_code == 400                      # wrong type


def test_worker_outage_times_out_to_failed():
    infra = build_infra(timeout=5)                                    # no worker started, 5 s task timeout
    c = create_app(infra["table"], infra["sm"]).test_client()
    rid = post(c, "k-out", order_id="o-5", amount_cents=1000).get_json()["id"]
    assert wait_status(c, rid, {"FAILED", "SETTLED"}, secs=40) == "FAILED"


def test_list_hides_idempotency_records(stack):
    _, c = stack
    post(c, "k-l", order_id="o-6", amount_cents=1000)
    rows = c.get("/refunds").get_json()
    assert len(rows) == 1 and rows[0]["order_id"] == "o-6"

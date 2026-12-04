import hashlib, json, os, uuid
import boto3
from botocore.exceptions import ClientError
from flask import Flask, jsonify, request

EP = dict(endpoint_url=os.environ.get("AWS_ENDPOINT", "http://localhost:4566"), region_name="us-east-1",
          aws_access_key_id="test", aws_secret_access_key="test")


def create_app(table="refunds", state_machine_arn=None):
    app = Flask(__name__)
    ddb, sfn = boto3.client("dynamodb", **EP), boto3.client("stepfunctions", **EP)
    sm = state_machine_arn or os.environ["STATE_MACHINE_ARN"]

    def view(item):
        return {"id": item["pk"]["S"], "status": item["status"]["S"], "order_id": item["order_id"]["S"],
                "amount_cents": int(item["amount_cents"]["N"]), "reason": item.get("reason", {"S": ""})["S"]}

    @app.post("/refunds")
    def create():
        key = request.headers.get("Idempotency-Key")
        body = request.get_json(silent=True) or {}
        if not key:
            return jsonify(error="Idempotency-Key header required"), 400
        if not isinstance(body.get("order_id"), str) or not isinstance(body.get("amount_cents"), int) or isinstance(body.get("amount_cents"), bool):
            return jsonify(error="order_id (string) and amount_cents (integer) required"), 400
        fp = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        rid = "rf-" + uuid.uuid4().hex[:12]
        try:   # one atomic write claims the idempotency key AND creates the refund
            ddb.transact_write_items(TransactItems=[
                {"Put": {"TableName": table, "Item": {"pk": {"S": f"idem#{key}"}, "refund_id": {"S": rid}, "fp": {"S": fp}},
                         "ConditionExpression": "attribute_not_exists(pk)"}},
                {"Put": {"TableName": table, "Item": {"pk": {"S": rid}, "status": {"S": "REQUESTED"}, "order_id": {"S": body["order_id"]},
                         "amount_cents": {"N": str(body["amount_cents"])}, "reason": {"S": str(body.get("reason", ""))}}}}])
        except ClientError as e:
            if e.response["Error"]["Code"] != "TransactionCanceledException":
                raise
            prior = ddb.get_item(TableName=table, Key={"pk": {"S": f"idem#{key}"}}, ConsistentRead=True).get("Item")
            if prior is None:
                return jsonify(error="conflict, retry"), 409
            if prior["fp"]["S"] != fp:
                return jsonify(error="Idempotency-Key reused with a different request"), 409
            return jsonify(view(ddb.get_item(TableName=table, Key={"pk": prior["refund_id"]}, ConsistentRead=True)["Item"])), 200
        sfn.start_execution(stateMachineArn=sm, name=rid, input=json.dumps({"refund_id": rid, "amount_cents": body["amount_cents"]}))
        return jsonify(view(ddb.get_item(TableName=table, Key={"pk": {"S": rid}}, ConsistentRead=True)["Item"])), 201

    @app.get("/refunds/<rid>")
    def get(rid):
        item = ddb.get_item(TableName=table, Key={"pk": {"S": rid}}, ConsistentRead=True).get("Item")
        return (jsonify(view(item)), 200) if item else (jsonify(error="not found"), 404)

    @app.get("/healthz")
    def health():
        return "ok"

    @app.get("/refunds")
    def list_():
        items = ddb.scan(TableName=table, Limit=100)["Items"]
        return jsonify([view(i) for i in items if not i["pk"]["S"].startswith("idem#")])

    @app.after_request
    def cors(r):   # dev-only: the Vite dev server runs on another origin
        r.headers["Access-Control-Allow-Origin"] = "*"; r.headers["Access-Control-Allow-Headers"] = "Content-Type, Idempotency-Key"
        return r

    return app

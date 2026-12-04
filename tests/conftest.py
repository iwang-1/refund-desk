import json, os, subprocess, time, uuid, boto3, pytest, signal
from api.app import create_app, EP

ROOT = os.path.dirname(os.path.dirname(__file__))
JAR = os.path.join(ROOT, "worker/build/libs/refund-worker-all.jar")


def build_infra(timeout=60):
    n = uuid.uuid4().hex[:6]
    sqs, ddb, sfn = (boto3.client(s, **EP) for s in ("sqs", "dynamodb", "stepfunctions"))
    table = f"refunds-{n}"
    ddb.create_table(TableName=table, KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
                     AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}], BillingMode="PAY_PER_REQUEST")
    dlq = sqs.create_queue(QueueName=f"pay-dlq-{n}")["QueueUrl"]
    dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    q = sqs.create_queue(QueueName=f"payments-{n}", Attributes={"VisibilityTimeout": "5",
        "RedrivePolicy": json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"})})["QueueUrl"]
    asl = open(os.path.join(ROOT, "workflow/refund.asl.json")).read().replace("${TABLE}", table).replace("${QUEUE}", q).replace("${TIMEOUT}", str(timeout))
    sm = sfn.create_state_machine(name=f"refund-{n}", definition=asl, roleArn="arn:aws:iam::000000000000:role/x")["stateMachineArn"]
    return dict(table=table, queue=q, dlq=dlq, sm=sm, sqs=sqs, ddb=ddb, sfn=sfn)


def start_worker(queue, table):
    p = subprocess.Popen(["java", "-jar", JAR], env={**os.environ, "PAYMENTS_QUEUE_URL": queue, "REFUNDS_TABLE": table},
                         stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "worker ready"
    return p


@pytest.fixture
def stack():
    infra = build_infra(timeout=60)
    w = start_worker(infra["queue"], infra["table"])
    client = create_app(infra["table"], infra["sm"]).test_client()
    yield infra, client
    w.send_signal(signal.SIGTERM); w.wait(5)


def wait_status(client, rid, want, secs=40):
    end = time.time() + secs
    while time.time() < end:
        s = client.get(f"/refunds/{rid}").get_json()["status"]
        if s in want: return s
        time.sleep(0.5)
    return s

"""Deploys the API image to a local kind cluster (context kind-rk) and drives a refund through the Service."""
import os, subprocess, time, pytest, requests
from conftest import ROOT, build_infra, start_worker, wait_status
import signal

def sh(c, **kw): return subprocess.run(c, shell=True, capture_output=True, text=True, cwd=ROOT, **kw)

pytestmark = pytest.mark.skipif(sh("kubectl --context kind-rk get nodes").returncode != 0, reason="no kind-rk cluster")


def test_api_runs_in_kubernetes_and_completes_a_refund():
    infra = build_infra(timeout=60)
    w = start_worker(infra["queue"], infra["table"])
    pf = None
    try:
        assert sh("docker build -q -t refund-api:dev .").returncode == 0
        assert sh("kind load docker-image refund-api:dev --name rk || ~/go/bin/kind load docker-image refund-api:dev --name rk").returncode == 0
        manifest = open(os.path.join(ROOT, "k8s/api.yaml")).read().replace("__TABLE__", infra["table"]).replace("__SM__", infra["sm"])
        assert subprocess.run("kubectl --context kind-rk apply -f -", shell=True, input=manifest, text=True, capture_output=True).returncode == 0
        r = sh("kubectl --context kind-rk rollout status deploy/refund-api --timeout=90s")
        assert r.returncode == 0, r.stdout + r.stderr
        pf = subprocess.Popen("kubectl --context kind-rk port-forward svc/refund-api 18080:80", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            try:
                if requests.get("http://localhost:18080/healthz", timeout=1).ok: break
            except requests.RequestException: time.sleep(0.5)
        res = requests.post("http://localhost:18080/refunds", json={"order_id": "k8s-1", "amount_cents": 4200}, headers={"Idempotency-Key": "k8s-key"})
        assert res.status_code == 201
        rid = res.json()["id"]
        end = time.time() + 40
        while time.time() < end and requests.get(f"http://localhost:18080/refunds/{rid}").json()["status"] not in ("SETTLED", "FAILED"): time.sleep(0.5)
        assert requests.get(f"http://localhost:18080/refunds/{rid}").json()["status"] == "SETTLED"
    finally:
        if pf: pf.terminate()
        sh("kubectl --context kind-rk delete -f k8s/api.yaml --ignore-not-found")
        w.send_signal(signal.SIGTERM); w.wait(5)

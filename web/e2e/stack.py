"""Starts a full local stack for the UI test: infra on LocalStack, Kotlin worker, Flask API on :5001."""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "..", "tests"), os.path.join(os.path.dirname(__file__), "..", "..")]
from conftest import build_infra, start_worker
from api.app import create_app

infra = build_infra(timeout=60)
start_worker(infra["queue"], infra["table"])
create_app(infra["table"], infra["sm"]).run(port=5001)

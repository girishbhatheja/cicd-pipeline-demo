"""Small inventory API used to demonstrate the CI/CD pipeline and Prometheus instrumentation."""
import os
import time

from flask import Flask, Response, abort, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

APP_VERSION = os.getenv("APP_VERSION", "dev")

REQUESTS = Counter(
    "app_http_requests_total", "HTTP requests", ["method", "endpoint", "status"]
)
LATENCY = Histogram(
    "app_http_request_duration_seconds", "Request latency", ["endpoint"]
)

# In-memory data keeps the demo dependency-free
SERVERS = {
    1: {"id": 1, "name": "esxi-01", "type": "hypervisor", "status": "running"},
    2: {"id": 2, "name": "k8s-cp-01", "type": "vm", "status": "running"},
    3: {"id": 3, "name": "k8s-wk-01", "type": "vm", "status": "running"},
}


def create_app() -> Flask:
    app = Flask(__name__)

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def record_metrics(response):
        endpoint = request.url_rule.rule if request.url_rule else "unknown"
        if endpoint != "/metrics":
            LATENCY.labels(endpoint).observe(time.perf_counter() - g.start)
            REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
        return response

    @app.get("/")
    def index():
        return jsonify(service="sample-app", version=APP_VERSION)

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.get("/api/servers")
    def list_servers():
        status = request.args.get("status")
        items = [s for s in SERVERS.values() if status is None or s["status"] == status]
        return jsonify(items)

    @app.get("/api/servers/<int:server_id>")
    def get_server(server_id: int):
        server = SERVERS.get(server_id)
        if server is None:
            abort(404)
        return jsonify(server)

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)

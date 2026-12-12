from backend.models.incident import Incident, IncidentSeverity
from backend.observability.alerts import AlertService, WebhookAlertSink


def make_incident():
    return Incident(
        service_id="SVC-001",
        service_name="Order Processing",
        title="Order Processing operational failure",
        description="HTTP_503",
        severity=IncidentSeverity.CRITICAL,
    )


def test_alert_service_is_noop_without_sink():
    assert AlertService().notify_incident(make_incident()) is False


def test_webhook_alert_sends_safe_incident_payload(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        captured["method"] = request.method
        captured["body"] = request.data.decode("utf-8")
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("backend.observability.alerts.urlopen", fake_urlopen)
    result = WebhookAlertSink("https://alerts.example.test/hook").send(
        make_incident()
    )

    assert result is True
    assert captured["method"] == "POST"
    assert "SVC-001" in captured["body"]
    assert "HTTP_503" not in captured["body"]


def test_webhook_failure_is_non_blocking(monkeypatch):
    def fail_urlopen(request, timeout):
        raise TimeoutError()

    monkeypatch.setattr("backend.observability.alerts.urlopen", fail_urlopen)

    assert WebhookAlertSink("https://alerts.example.test/hook").send(
        make_incident()
    ) is False

from app.core.metrics import MetricsRegistry


def test_counter_and_gauge_render_prometheus_text() -> None:
    metrics = MetricsRegistry()
    metrics.increment(
        "http_requests_total",
        labels={"path": "/health", "method": "GET", "status": 200},
    )
    metrics.set_gauge("worker_running", 1, labels={"worker": "rag"})

    rendered = metrics.render()

    assert "# TYPE http_requests_total counter" in rendered
    assert (
        'http_requests_total{method="GET",path="/health",status="200"} 1'
        in rendered
    )
    assert "# TYPE worker_running gauge" in rendered
    assert 'worker_running{worker="rag"} 1' in rendered


def test_histogram_buckets_are_cumulative() -> None:
    metrics = MetricsRegistry()
    metrics.observe(
        "request_duration_seconds",
        0.5,
        labels={"path": "/health"},
        buckets=(1.0, 2.0),
    )
    metrics.observe(
        "request_duration_seconds",
        1.5,
        labels={"path": "/health"},
        buckets=(1.0, 2.0),
    )

    rendered = metrics.render()

    assert (
        'request_duration_seconds_bucket{path="/health",le="1"} 1'
        in rendered
    )
    assert (
        'request_duration_seconds_bucket{path="/health",le="2"} 2'
        in rendered
    )
    assert (
        'request_duration_seconds_bucket{path="/health",le="+Inf"} 2'
        in rendered
    )
    assert 'request_duration_seconds_sum{path="/health"} 2' in rendered
    assert 'request_duration_seconds_count{path="/health"} 2' in rendered


def test_label_values_are_escaped() -> None:
    metrics = MetricsRegistry()
    metrics.increment("requests_total", labels={"path": 'a"b\\c\nd'})

    rendered = metrics.render()

    assert 'path="a\\"b\\\\c\\nd"' in rendered


def test_record_http_request_updates_counter_and_histogram() -> None:
    metrics = MetricsRegistry()
    metrics.record_http_request(
        method="GET",
        path="/health",
        status_code=200,
        duration_seconds=0.01,
    )

    rendered = metrics.render()

    assert (
        'http_requests_total{method="GET",path="/health",status="200"} 1'
        in rendered
    )
    assert "http_request_duration_seconds_count" in rendered

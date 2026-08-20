"""Optional OpenTelemetry bootstrap (ENABLE_OTEL=true + SDK installed)."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def setup_otel(app) -> bool:
    """Instrument FastAPI if enabled and packages are present. Returns True if active."""
    from app.config import get_settings

    s = get_settings()
    if not s.enable_otel:
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        logger.warning(
            "ENABLE_OTEL set but OpenTelemetry packages missing; "
            "pip install opentelemetry-sdk opentelemetry-exporter-otlp "
            "opentelemetry-instrumentation-fastapi"
        )
        return False

    endpoint = (s.otel_exporter_otlp_endpoint or "").strip()
    resource = Resource.create({"service.name": s.otel_service_name})
    provider = TracerProvider(resource=resource)
    if endpoint:
        exporter = OTLPSpanExporter(endpoint=endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))
    else:
        logger.info("OTEL enabled without OTLP endpoint — traces stay in-process only")
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)
    logger.info("OpenTelemetry FastAPI instrumentation enabled")
    return True

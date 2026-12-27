"""Optional English detector, loaded only if high recall is requested."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ._ages import age_spans, age_units_only
from ._spans import Span
from .models import Label

_LABELS = {
    "DATE_TIME": Label.DATE,
    "EMAIL_ADDRESS": Label.EMAIL,
    "IBAN_CODE": Label.BANK_ACCOUNT,
    "PHONE_NUMBER": Label.PHONE,
    "US_BANK_NUMBER": Label.BANK_ACCOUNT,
    "US_ITIN": Label.TAX_ID,
    "US_PASSPORT": Label.PASSPORT,
    "US_DRIVER_LICENSE": Label.DRIVERS_LICENSE,
    "US_SSN": Label.SSN,
    "ORGANIZATION": Label.ORG,
    "MEDICAL_LICENSE": Label.PROVIDER_ID,
    "UK_NHS": Label.HEALTH_PLAN_ID,
    "ID": Label.IDENTIFIER,
    "MAC_ADDRESS": Label.IDENTIFIER,
    "UUID": Label.IDENTIFIER,
}


def create_analyzer() -> Any:
    """Reuse an installed English model or load pinned data from our cache."""
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from spacy.util import is_package
    except ImportError as exc:
        raise RuntimeError(
            "Install veilspan[high-recall] to enable high recall"
        ) from exc

    model = "en_core_web_sm"
    if not is_package(model):
        from ._runtime import english_model

        model = english_model()
    engine = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": model}],
        }
    ).create_engine()
    return AnalyzerEngine(nlp_engine=engine)


def analyze(
    analyzer: Any, text: str, *, include_age_statistics: bool = False
) -> Iterator[Span]:
    ages = None
    for item in analyzer.analyze(text=text, language="en"):
        label = _LABELS.get(item.entity_type) or Label.__members__.get(
            item.entity_type, Label.OTHER
        )
        end = item.end
        if item.entity_type == "DATE_TIME":
            if ages is None:
                ages = dict(
                    age_spans(
                        text,
                        healthcare=False,
                        include_age_statistics=include_age_statistics,
                    )
                )
            age_end = ages.get(item.start)
            # Never shrink a span containing another value, such as a date.
            if age_end is not None and age_units_only(text, age_end, end):
                label, end = Label.AGE, age_end
        yield Span(item.start, end, label, item.score, "presidio")

"""Resumen de la calidad del historial de una acción."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from src.market_data import find_missing_quotes
from src.quote_quality import HistoryAssessment, QuoteReason, QuoteStatus, history_start
from src.trading_calendar import TradingCalendar


@dataclass(frozen=True)
class QualitySummary:
    instrument_id: str
    as_of: date
    expected_sessions: int
    missing_dates: tuple[date, ...]
    statuses: Counter[QuoteStatus]
    reasons: Counter[QuoteReason]
    valid_sessions: int
    has_minimum_history: bool
    has_initial_split_history: bool
    iqr_evaluated: int
    iqr_pending: int
    extreme_changes: int

    @property
    def history_message(self) -> str:
        """Explica el alcance de los controles de cantidad de datos."""
        if not self.has_minimum_history:
            return "Estimación no disponible. Se requieren 140 ruedas válidas."
        if not self.has_initial_split_history:
            return "Hay 140 ruedas válidas o más. Se requieren 200 para la división inicial."
        return "Se cumplen ambos mínimos de historial. Falta evaluar el modelo."


def summarize_quality(
    history: HistoryAssessment,
    calendar: TradingCalendar,
    instrument_id: str,
    as_of: date,
) -> QualitySummary:
    """Resume los últimos doce meses, incluso si la acción no tiene cotizaciones."""
    if not isinstance(instrument_id, str) or not instrument_id.strip():
        raise ValueError("Indicá el instrumento que querés resumir.")

    start = history_start(as_of)
    items = [a for a in history.assessments if start <= a.quote.trading_date <= as_of]
    quotes = tuple(item.quote for item in items)
    if any(quote.instrument_id != instrument_id for quote in quotes):
        raise ValueError("El historial no corresponde al instrumento solicitado.")

    # Una cotización pendiente sigue siendo un registro recibido.
    missing = find_missing_quotes(
        quotes, calendar, instrument_id, start, as_of + timedelta(days=1)
    )
    # Para contar una variación, los dos cierres deben estar dentro del período.
    valid_days = {
        item.quote.trading_date for item in items if item.status.counts_toward_minimum
    }
    days = [day for day in calendar.trading_dates if start <= day <= as_of]
    results = [
        history.iqr_results[current]
        for previous, current in zip(days, days[1:])
        if previous in valid_days and current in valid_days and current in history.iqr_results
    ]

    return QualitySummary(
        instrument_id=instrument_id,
        as_of=as_of,
        expected_sessions=len(days),
        missing_dates=missing,
        statuses=Counter(item.status for item in items),
        reasons=Counter(reason for item in items for reason in item.reasons),
        valid_sessions=history.count_valid_sessions(as_of),
        has_minimum_history=history.has_minimum_history(as_of),
        has_initial_split_history=history.has_initial_split_history(as_of),
        iqr_evaluated=sum(value is not None for value in results),
        iqr_pending=results.count(None),
        extreme_changes=results.count(True),
    )

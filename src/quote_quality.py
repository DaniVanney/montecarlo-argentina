from enum import Enum
from dataclasses import dataclass

from src.market_data import DailyQuote
from src.trading_calendar import TradingCalendar


class QuoteStatus(Enum):
    """Representa el estado de una cotización después de revisar sus datos."""

    VALID = "valid"
    VALID_WITH_NOTES = "valid_with_notes"
    PENDING_REVIEW = "pending_review"
    INVALID = "invalid"

    @property
    def counts_toward_minimum(self) -> bool:
        """Indica si la cotización cuenta para alcanzar el historial mínimo."""

        # Una observación no impide utilizar una cotización válida.
        return self in (
            QuoteStatus.VALID,
            QuoteStatus.VALID_WITH_NOTES,
        )

class QuoteReason(Enum):
    """Identifica los motivos registrados al revisar una cotización."""

    ZERO_VOLUME = "zero_volume"
    UNKNOWN_VOLUME = "unknown_volume"
    REPEATED_CLOSE = "repeated_close"
    FLAT_PRICES = "flat_prices"
    EXTREME_CHANGE = "extreme_change"
    UNCONFIRMED_CLOSE = "unconfirmed_close"
    OUTSIDE_CALENDAR = "outside_calendar"



@dataclass(frozen=True)
class QuoteAssessment:
    """Conserva una cotización junto con el resultado de su revisión."""

    quote: DailyQuote
    status: QuoteStatus
    reasons: tuple[QuoteReason, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.quote, DailyQuote):
            raise TypeError("Se debe proporcionar una cotización diaria.")

        if not isinstance(self.status, QuoteStatus):
            raise TypeError("El estado de la cotización no es válido.")

        if not isinstance(self.reasons, tuple):
            raise TypeError("Los motivos deben estar en una tupla.")

        for reason in self.reasons:
            if not isinstance(reason, QuoteReason):
                raise TypeError("El motivo de clasificación no es válido.")

        # Cada motivo debe registrarse una sola vez.
        if len(self.reasons) != len(set(self.reasons)):
            raise ValueError("La clasificación contiene motivos repetidos.")

        if self.status == QuoteStatus.VALID and self.reasons:
            raise ValueError("Una cotización válida sin observaciones no debe tener motivos.")

        # Si encontramos alguna particularidad, necesitamos explicar cuál fue.
        if self.status != QuoteStatus.VALID and not self.reasons:
            raise ValueError("Se debe indicar el motivo de la clasificación.")

def assess_quote(
    quote: DailyQuote,
    calendar: TradingCalendar,
    *,
    close_confirmed: bool,
    repeated_close: bool,
    extreme_change: bool,
) -> QuoteAssessment:
    """Evalúa una cotización y conserva los motivos de su clasificación."""

    if not isinstance(quote, DailyQuote):
        raise TypeError("Se debe proporcionar una cotización diaria.")

    if not isinstance(calendar, TradingCalendar):
        raise TypeError("Se debe proporcionar un calendario bursátil.")

    for value in (close_confirmed, repeated_close, extreme_change):
        if not isinstance(value, bool):
            raise TypeError("Los indicadores deben ser verdaderos o falsos.")

    # Necesitamos un calendario que cubra la fecha que estamos evaluando.
    if not calendar.start_date <= quote.trading_date < calendar.end_date:
        raise ValueError("El calendario no cubre la fecha de la cotización.")

    reasons = []

    if quote.trading_date not in calendar.trading_dates:
        reasons.append(QuoteReason.OUTSIDE_CALENDAR)

    if not close_confirmed:
        reasons.append(QuoteReason.UNCONFIRMED_CLOSE)

    # Un volumen desconocido debe distinguirse de un volumen informado en cero.
    if quote.volume is None:
        reasons.append(QuoteReason.UNKNOWN_VOLUME)

    elif quote.volume == 0:
        reasons.append(QuoteReason.ZERO_VOLUME)

    if repeated_close:
        reasons.append(QuoteReason.REPEATED_CLOSE)

    if quote.high_price == quote.low_price:
        reasons.append(QuoteReason.FLAT_PRICES)

    if extreme_change:
        reasons.append(QuoteReason.EXTREME_CHANGE)

    # Primero reunimos todos los motivos y después determinamos el estado.
    if QuoteReason.OUTSIDE_CALENDAR in reasons:
        status = QuoteStatus.INVALID

    elif (
        QuoteReason.ZERO_VOLUME in reasons
        or QuoteReason.UNKNOWN_VOLUME in reasons
        or QuoteReason.UNCONFIRMED_CLOSE in reasons
    ):
        status = QuoteStatus.PENDING_REVIEW

    elif reasons:
        status = QuoteStatus.VALID_WITH_NOTES

    else:
        status = QuoteStatus.VALID

    return QuoteAssessment(
        quote=quote,
        status=status,
        reasons=tuple(reasons),
    )
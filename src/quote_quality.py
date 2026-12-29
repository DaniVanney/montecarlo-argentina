from enum import Enum
from dataclasses import dataclass

from src.market_data import DailyQuote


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
from enum import Enum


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
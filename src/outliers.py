from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class IQRLimits:
    """Representa los límites para detectar variaciones de precio inusuales."""

    instrument_id: str
    q1: float
    q3: float
    multiplier: float = 1.5

    def __post_init__(self) -> None:
        if not isinstance(self.instrument_id, str):
            raise TypeError("El identificador del instrumento debe ser texto.")

        if not self.instrument_id.strip():
            raise ValueError("El identificador del instrumento no puede estar vacío.")

        # Los cuartiles pueden ser negativos porque representan variaciones de precio.
        for value in (self.q1, self.q3, self.multiplier):
            if type(value) not in (int, float):
                raise TypeError("Los cuartiles y el multiplicador deben ser números.")

            if not isfinite(value):
                raise ValueError("Los cuartiles y el multiplicador deben ser finitos.")

        if self.q1 > self.q3:
            raise ValueError("El primer cuartil no puede superar al tercero.")

        if self.multiplier <= 0:
            raise ValueError("El multiplicador debe ser positivo.")

    @property
    def iqr(self) -> float:
        """Calcula la distancia entre el primer y el tercer cuartil."""
        return self.q3 - self.q1

    @property
    def lower_limit(self) -> float:
        """Calcula el límite inferior de las variaciones habituales."""
        return self.q1 - self.multiplier * self.iqr

    @property
    def upper_limit(self) -> float:
        """Calcula el límite superior de las variaciones habituales."""
        return self.q3 + self.multiplier * self.iqr
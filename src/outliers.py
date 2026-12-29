from dataclasses import dataclass
from math import isfinite
from statistics import quantiles

from src.market_data import PriceChange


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


def calculate_iqr_limits(
    changes: tuple[PriceChange, ...],
    multiplier: float = 1.5,
) -> IQRLimits:
    """Calcula los límites estadísticos de las variaciones de una acción."""

    if not changes:
        raise ValueError("Se necesitan variaciones para calcular los cuartiles.")

    instrument_id = changes[0].instrument_id
    percentages = []

    for change in changes:
        # Cada acción tiene su propio comportamiento histórico.
        if change.instrument_id != instrument_id:
            raise ValueError("Las variaciones deben pertenecer al mismo instrumento.")

        value = change.percentage_change

        if type(value) not in (int, float):
            raise TypeError("Las variaciones deben ser números.")

        if not isfinite(value):
            raise ValueError("Las variaciones deben ser finitas.")

        percentages.append(value)

    # Usamos el mismo método de cálculo que empleamos al comparar con pandas.
    q1, _, q3 = quantiles(percentages, n=4, method="inclusive")

    return IQRLimits(
        instrument_id=instrument_id,
        q1=q1,
        q3=q3,
        multiplier=multiplier,
    )

def find_extreme_changes(changes: tuple[PriceChange, ...], limits: IQRLimits,) -> tuple[PriceChange, ...]:
    """Identifica las variaciones que superan los límites estadísticos."""

    extreme_changes = []

    for change in changes:
        # Los límites deben corresponder a la acción que estamos analizando.
        if change.instrument_id != limits.instrument_id:
            raise ValueError("Los límites pertenecen a otro instrumento.")

        value = change.percentage_change

        if type(value) not in (int, float):
            raise TypeError("Las variaciones deben ser números.")

        if not isfinite(value):
            raise ValueError("Las variaciones deben ser finitas.")

        # Conservamos la variación original para poder revisarla después.
        if value < limits.lower_limit or value > limits.upper_limit:
            extreme_changes.append(change)

    return tuple(extreme_changes)
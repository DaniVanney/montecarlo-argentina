from dataclasses import dataclass
from datetime import date
from math import isfinite

@dataclass(frozen=True)
class CorporateAction:
    """Registra los eventos corporativos informados para una acción"""

    instrument_id: str
    event_date: date

    #Guardamos el importe del dividendo por acción en pesos
    dividend: float | None = None

    #Un desdoblamiento de dos acciones por cada una se representa con 2.0
    split_ratio : float | None = None

    def __post_init__ (self) -> None:
        if not isinstance(self.instrument_id, str):
            raise TypeError("El identificador del instrumento debe ser texto")

        if not self.instrument_id.strip():
            raise ValueError("El identificador del instrumento no puede estar vacío")

        if type(self.event_date) is not date:
            raise TypeError("La fecha del evento debe ser una fecha sin hora")

        #Solo guardamos fechas en las que se informó algún evento
        if self.dividend is None and self.split_ratio is None:
            raise ValueError("Debe informarse un dividendo o un desdoblamiento")

        if self.dividend is not None:
            if type(self.dividend) not in (int, float):
                raise TypeError("El dividendo debe ser un número")

            if not isfinite(self.dividend) or self.dividend <=0:
                raise ValueError("El dividendo debe ser positivo y finito")

        if self.split_ratio is not None:
            if type(self.split_ratio) not in (int, float):
                raise TypeError("La proporción del desdoblamiento deber ser un número")

            if not isfinite(self.split_ratio) or self.split_ratio <= 0:
                raise ValueError("La proporción del desdoblamiento deber ser positiva y finita")
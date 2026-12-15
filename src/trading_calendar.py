from dataclasses import dataclass
from datetime import date

@dataclass(frozen=True)
class TradingCalendar:    
    """ Conserva las fechas de negociación previstas para un periodo"""

    #Estos límites indican qué período cubre el calendario
    start_date: date
    end_date : date

    #Guardamos la referencia para poder consultar el calendario original
    source_reference:str

    #Incluimos unicamente las fechas con negociación prevista
    trading_dates: tuple[date, ...]


    def __post_init__(self) -> None:
        #El calendario trabaja con fechas completas, sin horario
        if type(self.start_date) is not date:
            raise TypeError("La fecha inicial debe ser una fecha sin hora")

        if type(self.end_date) is not date:
            raise TypeError("La fecha final debe ser una fecha sin hora.")

        #El período debe cubrir al menos un día
        if self.start_date >= self.end_date:
            raise ValueError("La fecha inicial debe ser anterior a la fecha final")

        #Necesitamos conocer el origen del calendario para poder revisarlo
        if not isinstance(self.source_reference, str):
            raise TypeError("La referencia de origen debe ser texto")

        if not self.source_reference.strip():
            raise ValueError("La referencia de origen no puede estar vacía")


        #Las fechas del calendario deben preservarse sin modificaciones
        if not isinstance(self.trading_dates, tuple):
            raise TypeError("Las fechas de negociación deben estar en una tupla")

        previous_date = None

        for trading_date in self.trading_dates:
            if type(trading_date) is not date:
                raise TypeError("Cada rueda debe tener una fecha sin hora")

            #La fecha final marca el comienzo del siguiente periodo
            if not self.start_date <= trading_date < self.end_date:
                raise ValueError("La fecha de negociación está fuera del periodo")

            if previous_date is not None:
                if trading_date == previous_date:
                    raise ValueError("El calendario contiene una fecha repetida")

                if trading_date < previous_date:
                    raise ValueError("Las fechas de negociación están fuera de orden")


            previous_date = trading_date
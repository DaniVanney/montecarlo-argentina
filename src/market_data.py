from dataclasses import dataclass
from datetime import date
from math import isfinite

from src.trading_calendar import TradingCalendar

@dataclass(frozen=True)
class DailyQuote:
    """Representa los precios y el volumen de una acción en una fecha"""

    instrument_id : str
    trading_date : date
    currency : str
    open_price : float
    high_price : float
    low_price : float
    close_price : float

    #Un volúmen desconocido se conserva como None, sin convertirla en cero
    volume : int| None

    def __post_init__(self) -> None:
        if not isinstance(self.instrument_id, str):
            raise TypeError("El identificador del instrumento debe ser texto.")
        if not self.instrument_id.strip():
            raise ValueError("El identificador el instrumento no puede estar vacío.")

        #La fecha corresponde a la rueda en la que se registran los precios
        if type(self.trading_date) is not date:
            raise TypeError("La fecha de la rueda debe ser una fecha sin hora.")
        if not isinstance(self.currency, str):
            raise TypeError("La moneda debe ser texto.")
        if self.currency != "ARS":
            raise ValueError("La cotización debe estar expresada en pesos argentinos (ARS).") 


        prices= (self.open_price,
                 self.high_price,
                 self.low_price,
                 self.close_price,
                 )

        for price in prices:
            #Aceptamos enteros y decimales, pero no texto ni valores booleanos
            if type(price) not in (int, float):
                raise TypeError("Los precios deben ser números")
            if not isfinite(price) or price <=0:
                raise ValueError("Los precios deben ser positivos y finitos.")

        #Comparamos los precis después de comprobar cada valor
        if self.low_price > self.high_price:
            raise ValueError("El mínimo no puede superar al máximo.")
        if not self.low_price <= self.open_price <= self.high_price:
            raise ValueError("La apertura debe estar entre el mínimo y el máximo.")
        if not self.low_price <= self.close_price <= self.high_price:
            raise ValueError("El cierre debe estar entre el mínimo y el máximo.")

        #Si la fuente de datos informa el volumen, comprobamos que sea un conteo válido
        if self.volume is not None:
            if type(self.volume) is not int:
                raise TypeError("El volúmen debe ser un número entero")

            if self.volume < 0:
                raise ValueError("El volumen no puede ser negativo")

def check_duplicate_quotes(quotes: tuple[DailyQuote,...]) -> None:
    """Revisa que cada instrumento tenga una sola cotización por fecha """
    seen = set()

    for quote in quotes:
        # La fecha sola no alcanza para distinguir dos acciones distintas
        key = (quote.instrument_id, quote.trading_date)

        if key in seen:
            raise ValueError(f"Cotización duplicado para {quote.instrument_id}" f"el {quote.trading_date}")
        seen.add(key)

def check_quote_order(quotes: tuple[DailyQuote,...]) -> None:
    """Comprueba el orden cronológico de las cotizaciiones de cada instrumento"""

    last_dates={}

    for quote in quotes:
        #Cada acción puede tener un historial de fechas diferente
        previous_date = last_dates.get(quote.instrument_id)

        if previous_date is not None and quote.trading_date < previous_date:
            raise ValueError(
                f"Las cotizaciones de {quote.instrument_id} están fuera de orden."
                f"La fecha {quote.trading_date} aparece después de {previous_date}."
            )

        #Guardamos la fecha para compararla con la próxima cotización
        last_dates[quote.instrument_id] = quote.trading_date

def find_missing_dates(
        expected_dates: set[date],
        quote_dates: set[date],
) -> tuple[date,...]:
    """Identifica las fechas de negociación que faltan en el historial"""

    #Comprobamos las ruedas previstas con las cotizaciones en el historial
    missing_dates = expected_dates - quote_dates

    #Devolvemos  las hechas ordenadas para facilitar su revisión
    return tuple(sorted(missing_dates))

def find_missing_quotes (
        quotes:tuple[DailyQuote, ...],
        calendar : TradingCalendar,
        instrument_id: str,
        start_date: date,
        end_date: date,
) -> tuple[date, ...]:
    """Identifica las ruedas sincotización para una acción y un período"""

    if start_date >= end_date:
        raise ValueError("La fecha inicial debe ser anterior a la fecha final")

    #Comprobamos que el calendario cubra todo el período solicitado
    if start_date < calendar.start_date or end_date > calendar.end_date:
        raise ValueError("El calendario no cubre todo el período solicitado.")

    expected_dates = { 
        day for day in calendar.trading_dates
        if start_date <= day < end_date
    }

    #Solo nos interesan las cotizaciones del instrumento consultado

    quote_dates = {
        quote.trading_date for quote in quotes
        if quote.instrument_id == instrument_id and start_date <= quote.trading_date < end_date
    }
    return find_missing_dates(expected_dates, quote_dates)


def find_zero_volume_quotes(quotes: tuple[DailyQuote,...],) -> tuple[DailyQuote,...]:
    """Identifica las cotizaciones cuyo volumen informado es cero"""
    zero_volume_quotes =[]

    for quote in quotes:
        #Un volumen desconocido debe mantenerse separado del volumen cero
        if quote.volume ==0:
            zero_volume_quotes.append(quote)
    return tuple(zero_volume_quotes)


def find_unknown_volume_quotes(quotes: tuple[DailyQuote, ...],) -> tuple[DailyQuote,...]:
    """Identifica las cotizaciones cuyo volumen se desconoce"""
    unknown_volume_quotes =[]

    for quote in quotes :
        #Conservamos estas cotizaciones para revisar la información faltante
        if quote.volume is None:
            unknown_volume_quotes.append(quote)
    return tuple(unknown_volume_quotes)


def find_repeated_closes(quotes: tuple[DailyQuote, ...], )-> tuple[DailyQuote, ...]:
    """Identifica las cotizaciones que repiten el cierre anterior de cada acción"""
    check_duplicate_quotes(quotes)
    check_quote_order(quotes)

    last_closes={}
    repeated_quotes=[]
    for quote in quotes:
        #Consultamos el último cierre disponible de la misma acción
        previous_close = last_closes.get(quote.instrument_id)

        if previous_close is not None and quote.close_price == previous_close:
            repeated_quotes.append(quote)

        #Conservamos el cierre actual para la siguiente comparación
        last_closes[quote.instrument_id] = quote.close_price
    return tuple(repeated_quotes)


def find_flat_quotes( quotes: tuple[DailyQuote, ...],) -> tuple[DailyQuote, ...]:
    """Identifica las jornadas sin variación de precios durante la rueda"""
    flat_quotes=[]
    for quote in quotes:
        #Si el máximo y el mínimo coinciden, todos los precios son iguales
        if quote.high_price == quote.low_price:
            flat_quotes.append(quote)

    return tuple(flat_quotes)

def calculate_price_change(previous: DailyQuote, current: DailyQuote,) -> float:
    """Calcula la variación porcentual entre dos precios de cierre."""

    # Solo podemos comparar cotizaciones de la misma acción.
    if previous.instrument_id != current.instrument_id:
        raise ValueError("Las cotizaciones deben pertenecer al mismo instrumento.")

    if previous.trading_date >= current.trading_date:
        raise ValueError("La cotización anterior debe tener una fecha más antigua.")

    # Expresamos la diferencia respecto del precio de cierre anterior.
    price_difference = current.close_price - previous.close_price

    return (price_difference / previous.close_price) * 100

@dataclass(frozen=True)
class PriceChange:
    """Representa la variación porcentual entre dos cierres de una acción."""

    instrument_id: str

    # Conservamos ambas fechas para comprobar la continuidad entre ruedas.
    previous_date: date
    current_date: date

    percentage_change: float

def calculate_price_changes(
    quotes: tuple[DailyQuote, ...],
) -> tuple[PriceChange, ...]:
    """Calcula las variaciones entre cierres consecutivos de cada acción."""

    check_duplicate_quotes(quotes)
    check_quote_order(quotes)

    last_quotes = {}
    changes = []

    for quote in quotes:
        # Buscamos la última cotización disponible de la misma acción.
        previous = last_quotes.get(quote.instrument_id)

        if previous is not None:
            change = PriceChange(
                instrument_id=quote.instrument_id,
                previous_date=previous.trading_date,
                current_date=quote.trading_date,
                percentage_change=calculate_price_change(previous, quote),
            )

            changes.append(change)

        # La cotización actual será la referencia para la próxima comparación.
        last_quotes[quote.instrument_id] = quote

    return tuple(changes)

def find_non_consecutive_changes( changes: tuple[PriceChange, ...], calendar: TradingCalendar,) -> tuple[PriceChange, ...]:
    """Identifica las variaciones que abarcan más de una rueda bursátil."""

    # Asignamos una posición a cada rueda del calendario.
    positions = {}

    for position, day in enumerate(calendar.trading_dates):
        positions[day] = position

    non_consecutive = []

    for change in changes:
        previous = change.previous_date
        current = change.current_date

        # Necesitamos que ambas fechas sean ruedas previstas en el calendario.
        if previous not in positions or current not in positions:
            raise ValueError("Alguna de las fechas no figura en el calendario bursátil.")

        if previous >= current:
            raise ValueError("La fecha anterior debe preceder a la fecha actual.")

        # Una diferencia mayor a uno indica que hay ruedas intermedias.
        if positions[current] - positions[previous] > 1:
            non_consecutive.append(change)

    return tuple(non_consecutive)
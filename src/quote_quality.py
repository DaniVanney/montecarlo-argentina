from enum import Enum
from dataclasses import dataclass
from datetime import date, timedelta

from src.market_data import (DailyQuote,
                             check_duplicate_quotes,
                             check_quote_order,
                             calculate_price_changes,
                             find_non_consecutive_changes,)
from src.trading_calendar import TradingCalendar
from src.outliers import evaluate_historical_changes


def history_start(as_of: date) -> date:
    """Devuelve el primer día incluido en los últimos doce meses."""
    if type(as_of) is not date:
        raise TypeError("La fecha de evaluación debe ser una fecha sin hora.")

    if as_of.month == 2 and as_of.day == 29:
        return date(as_of.year - 1, 3, 1)

    return as_of.replace(year=as_of.year - 1) + timedelta(days=1)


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

@dataclass(frozen=True)
class HistoryAssessment:
    """Conserva la clasificación de las cotizaciones y el resultado del IQR."""

    assessments: tuple[QuoteAssessment, ...]

    # Guardamos por separado las variaciones que todavía no pudimos evaluar.
    iqr_results: dict[date, bool | None]

    def count_valid_sessions(self, as_of: date) -> int:
        """Cuenta las ruedas válidas de los últimos doce meses."""

        start_date = history_start(as_of)
        valid_sessions = 0

        for assessment in self.assessments:
            day = assessment.quote.trading_date

            # Solo contamos las ruedas disponibles dentro del último año.
            if start_date <= day <= as_of:
                if assessment.status.counts_toward_minimum:
                    valid_sessions += 1

        return valid_sessions

    def has_minimum_history(self, as_of: date) -> bool:
        """Comprueba si hay al menos 140 ruedas válidas al cierre indicado."""
        return self.count_valid_sessions(as_of) >= 140

    def has_initial_split_history(self, as_of: date) -> bool:
        """Comprueba el mínimo para la división cronológica inicial."""
        # El 70 % de 200 deja 140 ruedas antes de construir las variables del modelo.
        return self.count_valid_sessions(as_of) >= 200


def assess_history(
    quotes: tuple[DailyQuote, ...],
    calendar: TradingCalendar,
    *,
    confirmed_dates: set[date],
    as_of: date,
    minimum_changes: int = 30,
    multiplier: float = 1.5,
) -> HistoryAssessment:
    """Clasifica el historial de una acción hasta la fecha indicada."""

    if not isinstance(calendar, TradingCalendar):
        raise TypeError("Se debe proporcionar un calendario bursátil.")

    if type(as_of) is not date:
        raise TypeError("La fecha de evaluación debe ser una fecha sin hora.")

    if not isinstance(confirmed_dates, set):
        raise TypeError("Las fechas confirmadas deben estar en un conjunto.")

    for day in confirmed_dates:
        if type(day) is not date:
            raise TypeError("Cada cierre confirmado debe tener una fecha válida.")

    for quote in quotes:
        if not isinstance(quote, DailyQuote):
            raise TypeError("Cada registro debe ser una cotización diaria.")

        if quote.instrument_id != quotes[0].instrument_id:
            raise ValueError("Las cotizaciones deben pertenecer al mismo instrumento.")

        if quote.trading_date > as_of:
            raise ValueError("El historial contiene una cotización futura.")

    check_duplicate_quotes(quotes)
    check_quote_order(quotes)

    # Buscamos la rueda anterior según el calendario bursátil.
    previous_dates = {}

    for position, day in enumerate(calendar.trading_dates):
        if position > 0:
            previous_dates[day] = calendar.trading_dates[position - 1]

    usable_quotes = []
    usable_closes = {}
    repeated_dates = set()

    for quote in quotes:
        day = quote.trading_date
        previous_day = previous_dates.get(day)

        # Solo comparamos con un cierre utilizable de la rueda anterior.
        if previous_day in usable_closes:
            if quote.close_price == usable_closes[previous_day]:
                repeated_dates.add(day)

        # Primero revisamos los datos sin aplicar todavía el IQR.
        assessment = assess_quote(
            quote,
            calendar,
            close_confirmed=day in confirmed_dates,
            repeated_close=day in repeated_dates,
            extreme_change=False,
        )

        if assessment.status.counts_toward_minimum:
            usable_quotes.append(quote)
            usable_closes[day] = quote.close_price

    changes = calculate_price_changes(tuple(usable_quotes))

    # Una variación que abarca varias ruedas no equivale a una variación diaria.
    non_consecutive = find_non_consecutive_changes(changes, calendar)

    daily_changes = tuple(
        change for change in changes
        if change not in non_consecutive
    )

    iqr_results = evaluate_historical_changes(
        daily_changes,
        minimum_changes=minimum_changes,
        multiplier=multiplier,
    )

    assessments = []

    # Volvemos a recorrer todas las cotizaciones para conservar también
    # aquellas que quedaron pendientes de revisión o resultaron inválidas.
    for quote in quotes:
        day = quote.trading_date

        assessment = assess_quote(
            quote,
            calendar,
            close_confirmed=day in confirmed_dates,
            repeated_close=day in repeated_dates,
            extreme_change=iqr_results.get(day) is True,
        )

        assessments.append(assessment)

    return HistoryAssessment(
        assessments=tuple(assessments),
        iqr_results=iqr_results,
    )
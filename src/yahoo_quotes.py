from pandas import DataFrame, isna
from datetime import date
import yfinance as yf

from src.catalog import Instrument
from src.market_data import DailyQuote, check_duplicate_quotes


def convert_history(
        history: DataFrame,
        instrument: Instrument,
        currency: str,
) -> tuple[DailyQuote, ...]:
    """Convierte el historial diario de una acción en cotizaciones del proyecto"""
    columns = ["Open", "High", "Low", "Close", "Volume"]
    quotes = []

    #La primera posición de cada fila contiene la fecha de la rueda
    for day, opening, high, low, closing, volume in history[columns].itertuples(name=None):
        if isna(volume):
            volume = None
        elif isinstance(volume, float) and volume.is_integer():
            volume = int(volume)

        quote = DailyQuote(
            instrument_id = instrument.instrument_id,
            trading_date = day.date(),
            currency =currency,
            open_price = opening,
            high_price = high,
            low_price = low,
            close_price = closing,
            volume = volume,
        )

        quotes.append(quote)

    result = tuple(quotes)
    check_duplicate_quotes(result)
    return result

def download_history(instrument: Instrument, start:date, end: date,) -> tuple[Dataframe, dict]:
    """ Descarga cotizaciones diarias y comnprueba su símbolo y moneda"""
    if instrument.source_symbol is None:
        raise ValueError("El instrumento tiene el símbolo de  la fuente pendiente")

    if type(start) is not date or type(end) is not date:
        raise TypeError("El instrumento tiene el símbolo de la fuente pendiente.")

    if start >= end:
        raise ValueError("La fecha de descarga debe ser anterior  a la fecha final")

    stock = yf.Ticker(instrument.source_symbol)

    # Conservamos los eventos y las filas con datos faltantes para revisarlos.
    history = stock.history(start= start.isoformat(),
                            end = end.isoformat(),
                            interval = "id",
                            auto_adjust=False,
                            back_adjust= False,
                            repair= False,
                            actions= True,
                            keepna=True,
                            raise_errors= True,)

    if history.empty:
        raise ValueError("La fuente no devolvió cotizaciones para el periodo solicitado.")

    metadata= stock.get_history_metadata()

    if metadata.get("symbol") != instrument.source_symbol:
        raise ValueError("El símbolo recibido no coincide con el instrumento solicitado.")

    if metadata.get("currency") != "ARS":
        raise ValueError("La fuente debe informar precios en pesos argentinos (ARS)")

    return history, metadata
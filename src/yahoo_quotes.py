from pandas import DataFrame, isna
from datetime import date
import yfinance as yf

from src.catalog import Instrument
from src.market_data import (DailyQuote,check_duplicate_quotes,check_quote_order)
from src.corporate_actions import CorporateAction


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
    #Antes de devolver el historial, comprobamos que las fechas estén ordenadas y que ninguna ctización esté repetida
    check_duplicate_quotes(result)
    check_quote_order(result)

    return result

def download_history(instrument: Instrument, start:date, end: date,) -> tuple[DataFrame, dict]:
    """ Descarga cotizaciones diarias y comnprueba su símbolo y moneda"""
    if instrument.source_symbol is None:
        raise ValueError("El instrumento tiene el símbolo de  la fuente pendiente")

    if type(start) is not date or type(end) is not date:
        raise TypeError("Las fechas de descarga deben ser fechas sin hora.")

    if start >= end:
        raise ValueError("La fecha de descarga debe ser anterior  a la fecha final")

    stock = yf.Ticker(instrument.source_symbol)

    # Conservamos los eventos y las filas con datos faltantes para revisarlos.
    history = stock.history(start= start.isoformat(),
                            end = end.isoformat(),
                            interval = "1d",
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

def extract_corporate_actions(history: DataFrame, instrument: Instrument,) -> tuple[CorporateAction,...]:
    """Extrae los dividendos y desdoblamientos informados por Yahoo Finances"""
    columns = ["Dividends", "Stock Splits"]
    events = []

    for day, dividend, split_ratio, in history[columns].itertuples(name=None):
        #Un dato faltante no nos permite confirmar si hubo un evento
        if isna(dividend) or isna(split_ratio):
            raise ValueError(f"Faltan datos de eventos corporativos para el {day.date()}.")

        #Yahoo utiliza cero cuando no informa un evento en esa fecha.
        if dividend ==0 and split_ratio ==0:
            continue

        event = CorporateAction(
            instrument_id= instrument.instrument_id,
            event_date = day.date(),
            dividend = dividend if dividend != 0 else None,
            split_ratio = split_ratio if split_ratio != 0 else None,
        )

        events.append(event)

    return tuple(events)
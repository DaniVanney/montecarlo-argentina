import json
from datetime import date
from pathlib import Path

from src.trading_calendar import TradingCalendar

def load_trading_calendar(path: Path) -> TradingCalendar:
    """Lee un calendario bursátil desde un archivo JSON"""

    with path.open("r", encoding= "utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("El archivo debe contener los datos del calendario.")

    if not isinstance(data.get("trading_dates"), list):
        raise ValueError("El campo trading_dates debe contener una lista")

    #Las fechas del archivo están escritas como texto

    trading_dates = []

    for value in data["trading_dates"]:
        trading_dates.append(date.fromisoformat(value))

    #Al crear el calendario se comprueban sus fechas y procedencia
    return TradingCalendar(
        start_date=date.fromisoformat(data["start_date"]),
        end_date = date.fromisoformat(data["end_date"]),
        source_reference = data["source_reference"],
        trading_dates = tuple(trading_dates),
    )
# Calidad del historial por acción

Desde la raíz del proyecto, con el entorno virtual activo, abrí Python y pegá
el ejemplo completo. Requiere conexión a Yahoo Finance. La descarga puede
cambiar si el proveedor revisa los datos.

La comparación usa un calendario provisional y supone que los cierres
históricos ya estaban confirmados. En una evaluación real, las fechas confirmadas
deben ser las conocidas en el momento de emitir cada pronóstico.
El calendario debe cubrir los doce meses completos, incluso si la acción
tiene poca historia.

```python
from datetime import date
from pandas import bdate_range

from src.catalog import Instrument
from src.quality_summary import summarize_quality
from src.quote_quality import assess_history
from src.trading_calendar import TradingCalendar
from src.yahoo_quotes import convert_history, download_history

start = date(2025, 10, 24)
end = date(2026, 10, 24)
as_of = date(2026, 10, 23)

# Calendario provisional usado en la primera comparación de ambas acciones.
closed = {
    date(2025, 11, 24), date(2025, 12, 8), date(2025, 12, 25), date(2025, 12, 31),
    date(2026, 1, 1), date(2026, 2, 16), date(2026, 2, 17), date(2026, 3, 24),
    date(2026, 4, 2), date(2026, 4, 3), date(2026, 5, 1), date(2026, 5, 25),
    date(2026, 6, 15), date(2026, 7, 9), date(2026, 8, 17), date(2026, 10, 12),
}
weekdays = bdate_range(start, end, inclusive="left")
days = tuple(day.date() for day in weekdays if day.date() not in closed)
calendar = TradingCalendar(start, end, "Calendario provisional del paso 5.5.7", days)

instruments = (
    Instrument("GGAL-B", "GGAL", "Grupo Financiero Galicia S.A.", "B", "Líder", "GGAL.BA"),
    Instrument("RIGO-B", "RIGO", "Rigolleau S.A.", "B", "General", "RIGO.BA"),
)

for instrument in instruments:
    data, metadata = download_history(instrument, start, end)
    quotes = convert_history(data, instrument, metadata["currency"])

    # Para este ejercicio asumimos que los cierres históricos ya se confirmaron.
    confirmed = {quote.trading_date for quote in quotes} & set(days)
    history = assess_history(quotes, calendar, confirmed_dates=confirmed, as_of=as_of)
    summary = summarize_quality(history, calendar, instrument.instrument_id, as_of)

    print(summary.instrument_id, summary.as_of)
    print("Ruedas válidas", summary.valid_sessions, "de", summary.expected_sessions)
    print("Fechas faltantes", summary.missing_dates)
    print("Estados", {key.value: n for key, n in summary.statuses.items()})
    print("Motivos", {key.value: n for key, n in summary.reasons.items()})
    print("Variaciones evaluadas", summary.iqr_evaluated)
    print("Sin historial para el IQR", summary.iqr_pending)
    print("Movimientos extremos", summary.extreme_changes)
    print(summary.history_message)
```

## Cómo interpretar el resultado

- Se cuentan las ruedas válidas, con o sin observaciones. Una cotización
  pendiente se conserva y se distingue de una fecha sin cotización.
- Cada cotización tiene un estado y puede tener varios motivos.
- El IQR compara ruedas consecutivas utilizables. Las primeras 30 variaciones
  quedan pendientes por falta de antecedentes, sin invalidar sus cierres.
- El control de 140 ruedas se aplica a cada fecha de pronóstico. Con 200
  observaciones, el 70 % inicial aporta 140 antes de construir las variables.
  Superar ambos mínimos por sí solo no habilita un pronóstico.

Para revisar el cálculo sin conexión, ejecutá desde la terminal
`python -m unittest discover -s tests -v`. Las pruebas usan datos ficticios.

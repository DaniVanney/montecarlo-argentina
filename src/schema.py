import sqlite3

def create_catalog_snapshots_table(connection: sqlite3.Connection) -> None:
    """Creamos la tabla que conserva las distintas versiones del catálogo"""

    # Podemos crear la tabla sin afectar las versiones ya guardadas.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS catalog_snapshots(
            snapshot_id INTEGER PRIMARY KEY,
            reference_date TEXT NOT NULL,
            source_reference TEXT NOT NULL
                CHECK (length(trim(source_reference)) > 0),
            created_at TEXT NOT NULL
        )
        """
    )

def create_instruments_table(connection: sqlite3.Connection) -> None:
    """Crea la tabla de instrumentos de cada versión del catálogo"""
    #Una acción puede aparecer en distintas versiones del catálogo
    connection.execute(
            """
            CREATE TABLE IF NOT EXISTS instruments (
                snapshot_id INTEGER NOT NULL,
                instrument_id TEXT NOT NULL CHECK (length(trim(instrument_id)) > 0),
                company_id TEXT NOT NULL CHECK (length(trim(company_id)) > 0),
                company_name TEXT NOT NULL CHECK (length(trim(company_name)) > 0),
                share_class TEXT NOT NULL CHECK (length(trim(share_class)) > 0),
                panel TEXT NOT NULL CHECK (panel IN ('Líder', 'General')),
                source_symbol TEXT CHECK (length(trim(source_symbol)) > 0),

                PRIMARY KEY (snapshot_id, instrument_id),
                FOREIGN KEY (snapshot_id) REFERENCES catalog_snapshots(snapshot_id)
            
            )
            """
    )

def create_downloads_table(connection: sqlite3.Connection) -> None:
    """Crea la tabla que conserva el historial de descargas"""
    #Registramos también los intentos fallidos para conocer su motivo
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS downloads (
            download_id INTEGER PRIMARY KEY,
            snapshot_id INTEGER NOT NULL,
            instrument_id TEXT NOT NULL,
            source TEXT NOT NULL CHECK (length(trim(source)) > 0),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            downloaded_at TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN('success', 'failed')),
            error_message TEXT,

            CHECK (start_date < end_date),

            CHECK(
            (status = 'success' AND error_message IS NULL)
            OR
            (status = 'failed' AND error_message IS NOT NULL AND length(trim(error_message)) > 0)
            ),

            FOREIGN KEY(snapshot_id, instrument_id)
                REFERENCES instruments(snapshot_id, instrument_id)
        )
        """
    )

def create_daily_quotes_table(connection: sqlite3.Connection) -> None:
    """Crea las cotizaciones diarias"""
    #Conservamos los precios originales de cada descarga
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_quotes(
            quote_id INTEGER PRIMARY KEY,
            download_id INTEGER NOT NULL,
            trading_date TEXT NOT NULL,
            currency TEXT NOT NULL CHECK (currency = 'ARS'),

            open_price REAL NOT NULL CHECK (open_price > 0),
            high_price REAL NOT NULL CHECK(high_price > 0),
            low_price REAL NOT NULL CHECK(low_price > 0),
            close_price REAL NOT NULL CHECK(close_price > 0),

            volume INTEGER CHECK(volume >= 0),

            CHECK(low_price <= high_price),
            CHECK(open_price BETWEEN low_price AND high_price),
            CHECK(close_price BETWEEN low_price AND high_price),

            UNIQUE(download_id, trading_date),

            FOREIGN KEY(download_id) REFERENCES downloads(download_id)
        ) STRICT
        """
    )

def create_corporate_actions_table(connection: sqlite3.Connection) -> None:
    """Crea la tabla de dividendos y desdoblamientos"""
    #Una acción puede registrar ambos eventos en la misma fecha
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS corporate_actions(
            action_id INTEGER PRIMARY KEY,
            download_id INTEGER NOT NULL,
            event_date TEXT NOT NULL,

            dividend REAL CHECK (dividend > 0),
            split_ratio REAL CHECK (split_ratio > 0),

            CHECK(dividend IS NOT NULL OR split_ratio IS NOT NULL),

            UNIQUE(download_id, event_date),

            FOREIGN KEY(download_id) REFERENCES downloads(download_id)
        ) STRICT
        """
    )

def create_quote_assessments_table(connection: sqlite3.Connection) -> None:
    """Crea la tabla de evaluaciones de calidad para las cotizaciones"""

    #Una cotización puede revisarse nuevamente si recibimos información adicional
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS quote_assessments(
            assessment_id INTEGER PRIMARY KEY,
            quote_id INTEGER NOT NULL,

            status TEXT NOT NULL CHECK(
                status IN ('valid',
                            'valid_with_notes',
                            'pending_review',
                            'invalid'
                )
            ),
            iqr_result TEXT NOT NULL CHECK(
                iqr_result IN(
                    'normal',
                    'extreme',
                    'insufficient_history',
                    'not_applicable'
                )
            ),
            as_of TEXT NOT NULL,
            assessed_at TEXT NOT NULL,

            FOREIGN KEY (quote_id) REFERENCES daily_quotes(quote_id)
        ) STRICT
        """
    )
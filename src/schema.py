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
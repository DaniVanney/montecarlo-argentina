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
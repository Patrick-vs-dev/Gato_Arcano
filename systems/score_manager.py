from datetime import datetime
import json
from pathlib import Path
import sqlite3


class ScoreManager:
    """Gerencia o ranking do Gato Arcano usando SQLite."""

    def __init__(self, project_root, limit=8):
        self.project_root = Path(project_root)
        self.data_dir = self.project_root / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.db_path = self.data_dir / "historico_pontuacoes.db"
        self.json_path = self.data_dir / "historico_pontuacoes.json"
        self.limit = max(1, int(limit))

        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self._create_tables()
        self._migrate_json_history()

    def _create_tables(self):
        with self.connection:
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS pontuacoes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    score INTEGER NOT NULL CHECK (score >= 0),
                    mode TEXT NOT NULL CHECK (mode IN ('solo', 'duo')),
                    date TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS configuracoes (
                    chave TEXT PRIMARY KEY,
                    valor TEXT NOT NULL
                )
                """
            )

    def _migrate_json_history(self):
        """Importa o histórico JSON antigo uma única vez, sem apagá-lo."""
        migration_key = "historico_json_importado_v1"
        row = self.connection.execute(
            "SELECT valor FROM configuracoes WHERE chave = ?",
            (migration_key,),
        ).fetchone()

        if row is not None:
            return

        records = []
        if self.json_path.is_file():
            try:
                loaded = json.loads(self.json_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    records = loaded
            except (OSError, json.JSONDecodeError):
                records = []

        with self.connection:
            for record in records:
                if not isinstance(record, dict):
                    continue
                try:
                    score = max(0, int(record.get("score", 0)))
                except (TypeError, ValueError):
                    continue

                mode = "duo" if record.get("mode") == "duo" else "solo"
                date = str(record.get("date") or datetime.now().strftime("%d/%m/%Y"))
                timestamp = str(record.get("timestamp") or datetime.now().isoformat(timespec="seconds"))

                self.connection.execute(
                    """
                    INSERT INTO pontuacoes (score, mode, date, timestamp)
                    VALUES (?, ?, ?, ?)
                    """,
                    (score, mode, date, timestamp),
                )

            self.connection.execute(
                "INSERT INTO configuracoes (chave, valor) VALUES (?, ?)",
                (migration_key, "1"),
            )

    def add_score(self, score, mode):
        now = datetime.now()
        record = (
            max(0, int(score)),
            "duo" if mode == "duo" else "solo",
            now.strftime("%d/%m/%Y"),
            now.isoformat(timespec="seconds"),
        )

        with self.connection:
            self.connection.execute(
                """
                INSERT INTO pontuacoes (score, mode, date, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                record,
            )

            # Mantém somente as melhores pontuações, como na versão JSON.
            self.connection.execute(
                """
                DELETE FROM pontuacoes
                WHERE id NOT IN (
                    SELECT id
                    FROM pontuacoes
                    ORDER BY score DESC, timestamp DESC, id DESC
                    LIMIT ?
                )
                """,
                (self.limit,),
            )

    def get_scores(self):
        rows = self.connection.execute(
            """
            SELECT score, mode, date, timestamp
            FROM pontuacoes
            ORDER BY score DESC, timestamp DESC, id DESC
            LIMIT ?
            """,
            (self.limit,),
        ).fetchall()

        return [dict(row) for row in rows]

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None

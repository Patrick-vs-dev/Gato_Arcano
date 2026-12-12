from datetime import datetime
import json
from pathlib import Path


class ScoreManager:
    """Mantém o histórico local das melhores partidas do Gato Arcano."""

    def __init__(self, project_root, limit=8):
        self.path = Path(project_root) / "data" / "historico_pontuacoes.json"
        self.limit = limit
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.records = self._load()

    def _load(self):
        if not self.path.is_file():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def add_score(self, score, mode):
        record = {
            "score": max(0, int(score)),
            "mode": "duo" if mode == "duo" else "solo",
            "date": datetime.now().strftime("%d/%m/%Y"),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }
        self.records.append(record)
        self.records.sort(
            key=lambda item: (
                int(item.get("score", 0)),
                item.get("timestamp", ""),
            ),
            reverse=True,
        )
        self.records = self.records[: self.limit]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def get_scores(self):
        return list(self.records)

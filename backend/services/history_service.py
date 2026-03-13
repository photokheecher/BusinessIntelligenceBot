import json
import logging
import os
import sqlite3
from datetime import date, datetime

logger = logging.getLogger(__name__)


def json_serial(obj):
    """JSON serializer for objects not serializable by default json code"""
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if hasattr(obj, "isoformat"):  # Handles pandas Timestamp
        return obj.isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")


class HistoryService:
    def __init__(self, db_path="data/chat_history.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset TEXT,
                    query TEXT,
                    sql TEXT,
                    chart_type TEXT,
                    explanation TEXT,
                    thinking TEXT,
                    data TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Migration for existing DBs
            try:
                conn.execute("ALTER TABLE insights ADD COLUMN thinking TEXT")
            except sqlite3.OperationalError:
                pass  # Already exists
            conn.commit()

    def add_insight(self, dataset, query, sql, chart_type, explanation, thinking, data):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO insights (dataset, query, sql, chart_type, explanation, thinking, data) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        dataset,
                        query,
                        sql,
                        chart_type,
                        explanation,
                        thinking,
                        json.dumps(data, default=json_serial),
                    ),
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to save insight to history: {e}")

    def get_history(self, dataset=None, limit=50):
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                if dataset:
                    cursor = conn.execute(
                        "SELECT * FROM insights WHERE dataset = ? ORDER BY timestamp DESC LIMIT ?",
                        (dataset, limit),
                    )
                else:
                    cursor = conn.execute(
                        "SELECT * FROM insights ORDER BY timestamp DESC LIMIT ?",
                        (limit,),
                    )

                rows = cursor.fetchall()
                # Return in chronological order (oldest first) as requested for WhatsApp style bottom-sorting
                results = []
                for row in reversed(rows):
                    results.append(
                        {
                            "id": row["id"],
                            "dataset": row["dataset"],
                            "query": row["query"],
                            "sql": row["sql"],
                            "chart_type": row["chart_type"],
                            "explanation": row["explanation"],
                            "thinking": row["thinking"],
                            "data": json.loads(row["data"]),
                            "timestamp": row["timestamp"],
                        }
                    )
                return results
        except Exception as e:
            logger.error(f"Failed to retrieve history: {e}")
            return []


history_service = HistoryService()

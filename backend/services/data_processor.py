import logging
import os
from typing import Any, Dict, List

import chromadb
import duckdb
import pandas as pd

logger = logging.getLogger(__name__)


class DataProcessor:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.active_df = None
        self.active_filename = None
        self.chroma_client = chromadb.PersistentClient(
            path=os.path.join(data_dir, ".chroma")
        )
        self.collection = self.chroma_client.get_or_create_collection(name="entities")

    def load_dataset(self, filename: str):
        logger.info(f"Loading dataset from: {filename}")
        file_path = os.path.join(self.data_dir, filename)
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            raise FileNotFoundError(f"Dataset {filename} not found")

        try:
            self.active_df = pd.read_csv(file_path, encoding="utf-8")
            logger.info("Successfully loaded CSV with utf-8 encoding.")
        except UnicodeDecodeError:
            logger.warning("Failed to load CSV with utf-8, attempting latin1.")
            self.active_df = pd.read_csv(file_path, encoding="latin1")
            logger.info("Successfully loaded CSV with latin1 encoding.")
        self.active_filename = filename

        # Index categorical columns for Hybrid Entity Correction
        categorical_cols = ["product_category", "customer_region", "payment_method"]
        logger.info(f"Indexing categorical columns: {categorical_cols}")
        for col in categorical_cols:
            if col in self.active_df.columns:
                unique_values = self.active_df[col].dropna().unique().tolist()
                logger.info(
                    f"Indexing {len(unique_values)} unique values for column '{col}'"
                )
                for i, val in enumerate(unique_values):
                    self.collection.upsert(
                        ids=[f"{col}_{i}"],
                        documents=[str(val)],
                        metadatas=[{"column": col, "value": str(val)}],
                    )

        return self.active_df

    def entity_search(self, term: str, n_results: int = 3) -> List[Dict[str, Any]]:
        """Finds closest matching entities in the cached categorical indices."""
        results = self.collection.query(query_texts=[term], n_results=n_results)
        matches = []
        if results["metadatas"]:
            for metadata in results["metadatas"][0]:
                matches.append(metadata)
        return matches

    def get_schema_description(self) -> str:
        if self.active_df is None:
            return "No dataset loaded."

        # Enhanced schema description using Data Dictionary logic
        description_map = {
            "order_id": "Unique identifier for transactions.",
            "order_date": "Timestamp of sale (YYYY-MM-DD).",
            "product_category": "Department (Books, Fashion, etc.).",
            "total_revenue": "Final monetary value (Discounted Price * Quantity).",
        }

        schema = []
        schema.append(f"Table Name: df (Source: {self.active_filename})")
        schema.append("Columns:")
        for col in self.active_df.columns:
            dtype = self.active_df[col].dtype
            desc = description_map.get(col, "General transaction attribute.")
            sample_values = self.active_df[col].dropna().unique()[:3].tolist()
            schema.append(f"  - {col} ({dtype}): {desc}. Examples: {sample_values}")

        return "\n".join(schema)

    def execute_query(self, sql: str) -> List[Dict[str, Any]]:
        logger.info(f"Executing SQL: {sql}")
        if self.active_df is None:
            logger.error("Attempted to execute query but no dataset is loaded.")
            raise ValueError("No dataset loaded.")

        # Use DuckDB to query the pandas DataFrame
        # We explicitly name the variable 'df' for DuckDB's scope inspection
        df = self.active_df  # noqa: F841
        try:
            # Registering as 'df' for the query
            # We use a dummy query first to ensure 'df' registration is recognized if needed
            duckdb.query("SELECT 1").to_df()
            result_df = duckdb.query(sql).to_df()
            logger.info(f"Successfully executed query. Returned {len(result_df)} rows.")
            return result_df.to_dict(orient="records")
        except Exception as e:
            logger.error(f"SQL execution failed: {str(e)}")
            raise Exception(f"SQL Execution Error: {str(e)}") from e


data_processor = DataProcessor(
    os.path.join(os.path.dirname(__file__), "..", "..", "data")
)

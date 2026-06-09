"""
=============================================================================
SPARK LAYER — SparkSession + Delta Lake Manager
=============================================================================

Provides a unified SparkSession with Delta Lake support for both local
development and Databricks production environments.

Key Features:
  - Automatic environment detection (Databricks runtime vs local)
  - Delta Lake configuration for ACID transactions, time travel, OPTIMIZE
  - Unity Catalog three-level namespace support
  - Convenience methods for Delta table CRUD operations
  - Structured Streaming checkpoint management

Usage:
    from spark.spark_manager import get_spark
    spark = get_spark()
    df = spark.read.table("semantic_medallion.bronze.bronze_nfip_claims")
=============================================================================
"""

import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql.types import StructType, StructField

# Add project root for config import
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import config

# ---------------------------------------------------------------------------
# Global SparkSession singleton
# ---------------------------------------------------------------------------
_spark: Optional[SparkSession] = None


class SparkManager:
    """
    Manages SparkSession lifecycle with Delta Lake and Unity Catalog support.

    Handles the differences between local development and Databricks runtime:
      - Local: Creates SparkSession with local[*] master, Delta Lake JARs
      - Databricks: Uses the pre-existing SparkSession with Unity Catalog

    Delta Lake features enabled:
      - ACID transactions (MERGE, UPDATE, DELETE)
      - Time travel (VERSION AS OF, TIMESTAMP AS OF)
      - Auto-compaction and optimization
      - Schema evolution and enforcement
      - Change Data Feed (CDF)
    """

    def __init__(self, app_name: Optional[str] = None):
        self.app_name = app_name or config.spark.app_name
        self.is_databricks = config.run_mode == "databricks"

    def create_session(self) -> SparkSession:
        """Create or retrieve the SparkSession with Delta Lake support."""
        global _spark

        if _spark is not None:
            return _spark

        if self.is_databricks:
            _spark = self._create_databricks_session()
        else:
            _spark = self._create_local_session()

        # Set global Spark configurations
        _spark.conf.set("spark.sql.session.timeZone", "UTC")
        _spark.conf.set("spark.sql.adaptive.enabled", "true")
        _spark.conf.set("spark.sql.adaptive.coalescePartitions.enabled", "true")

        # Delta Lake-specific optimizations
        if config.spark.delta_auto_optimize:
            _spark.conf.set("spark.databricks.delta.optimizeWrite.enabled", "true")
            _spark.conf.set("spark.databricks.delta.autoCompact.enabled", "true")

        return _spark

    def _create_local_session(self) -> SparkSession:
        """Create a local SparkSession with Delta Lake JARs."""
        builder = (
            SparkSession.builder
            .appName(self.app_name)
            .master(config.spark.master)
            .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config("spark.sql.catalog.spark_catalog",
                    "org.apache.spark.sql.delta.catalog.DeltaCatalog")
            .config("spark.sql.warehouse.dir",
                    str(config.DATA_DIR / "spark_warehouse"))
            .config("spark.driver.memory", "4g")
            .config("spark.executor.memory", "4g")
            .config("spark.sql.shuffle.partitions",
                    str(config.spark.shuffle_partitions))
            .config("spark.databricks.delta.schema.autoMerge.enabled", "true")
            .config("spark.databricks.delta.retentionDurationCheck.enabled", "false")
        )

        # Configure Delta Lake package if not using Databricks runtime
        # In a real deployment, the delta-spark package is installed via pip
        # and the JARs are resolved automatically
        return builder.getOrCreate()

    def _create_databricks_session(self) -> SparkSession:
        """Retrieve the pre-existing Databricks SparkSession."""
        builder = SparkSession.builder.appName(self.app_name)
        builder.config("spark.databricks.delta.schema.autoMerge.enabled", "true")
        return builder.getOrCreate()

    # -----------------------------------------------------------------------
    # Delta Table Operations
    # -----------------------------------------------------------------------

    def create_database(self, catalog: str, schema: str,
                        location: Optional[str] = None,
                        comment: Optional[str] = None) -> None:
        """Create a database/schema in Unity Catalog convention."""
        spark = self.get_session()
        full_name = f"{catalog}.{schema}"

        create_sql = f"CREATE DATABASE IF NOT EXISTS {full_name}"
        if comment:
            create_sql += f" COMMENT '{comment}'"
        if location and not self.is_databricks:
            create_sql += f" LOCATION '{location}'"

        spark.sql(create_sql)

    def create_catalog(self, catalog_name: Optional[str] = None) -> None:
        """Create the Unity Catalog catalog if it doesn't exist."""
        name = catalog_name or config.catalog.catalog_name
        spark = self.get_session()
        spark.sql(f"CREATE CATALOG IF NOT EXISTS {name}")
        spark.sql(f"USE CATALOG {name}")

    def init_all_schemas(self) -> None:
        """Initialize all medallion layer schemas."""
        catalog = config.catalog.catalog_name

        if self.is_databricks:
            self.create_catalog(catalog)

        schemas = [
            (catalog, config.catalog.bronze_schema,
             "Raw ingested data from FEMA OpenFEMA API"),
            (catalog, config.catalog.silver_schema,
             "Cleaned, validated, and deduplicated data"),
            (catalog, config.catalog.gold_schema,
             "Business aggregates, KPIs, and risk scores"),
            (catalog, config.catalog.semantic_schema,
             "RDF knowledge graph, glossary, and metric definitions"),
        ]

        for cat, schema, comment in schemas:
            self.create_database(cat, schema, comment=comment)

    def write_delta_table(self, df: DataFrame, catalog: str, schema: str,
                          table_name: str, mode: str = "append",
                          partition_by: Optional[List[str]] = None,
                          merge_keys: Optional[List[str]] = None,
                          target_path: Optional[str] = None) -> None:
        """
        Write a DataFrame to a Delta table.

        Args:
            df: DataFrame to write
            catalog: Unity Catalog catalog name
            schema: Unity Catalog schema name
            table_name: Target table name
            mode: Write mode (append, overwrite, merge)
            partition_by: Columns to partition by
            merge_keys: Columns to use for MERGE (when mode="merge")
            target_path: Optional explicit path for local mode
        """
        full_table = f"{catalog}.{schema}.{table_name}"

        writer = (
            df.write
            .format("delta")
            .mode(mode)
            .option("mergeSchema", "true")
        )

        if partition_by:
            writer = writer.partitionBy(*partition_by)

        if self.is_databricks:
            writer.saveAsTable(full_table)
        else:
            path = target_path or str(
                config.DATA_DIR / catalog / schema / table_name
            )
            writer.save(path)

    def read_delta_table(self, catalog: str, schema: str,
                         table_name: str,
                         version: Optional[int] = None,
                         timestamp: Optional[str] = None) -> DataFrame:
        """
        Read a Delta table with optional time travel.

        Args:
            catalog: Unity Catalog catalog name
            schema: Unity Catalog schema name
            table_name: Table name
            version: Read specific version (time travel)
            timestamp: Read as of timestamp (time travel)
        """
        spark = self.get_session()
        full_table = f"{catalog}.{schema}.{table_name}"

        reader = spark.read.format("delta")

        if version is not None:
            reader = reader.option("versionAsOf", version)
        if timestamp is not None:
            reader = reader.option("timestampAsOf", timestamp)

        try:
            return reader.table(full_table)
        except Exception:
            # Try local path
            path = str(config.DATA_DIR / catalog / schema / table_name)
            return reader.load(path)

    def merge_into(self, source_df: DataFrame, catalog: str, schema: str,
                   table_name: str, merge_condition: str,
                   update_set: Dict[str, str],
                   insert_columns: Optional[Dict[str, str]] = None) -> None:
        """
        Perform a Delta Lake MERGE operation.

        Args:
            source_df: Source DataFrame with new/updated records
            catalog, schema, table_name: Target table
            merge_condition: SQL merge condition (e.g., "target.id = source.id")
            update_set: Dict of target_col -> source_expr for UPDATE
            insert_columns: Dict of target_col -> source_expr for INSERT
        """
        from delta.tables import DeltaTable

        full_table = f"{catalog}.{schema}.{table_name}"
        spark = self.get_session()

        target = DeltaTable.forName(spark, full_table)

        update_expr = {k: v for k, v in update_set.items()}
        insert_expr = insert_columns if insert_columns else update_set

        (
            target.alias("target")
            .merge(source_df.alias("source"), merge_condition)
            .whenMatchedUpdate(set=update_expr)
            .whenNotMatchedInsert(values=insert_expr)
            .execute()
        )

    def optimize_table(self, catalog: str, schema: str,
                       table_name: str, zorder_by: Optional[List[str]] = None) -> None:
        """Run OPTIMIZE on a Delta table for compaction and Z-ordering."""
        spark = self.get_session()
        full_table = f"{catalog}.{schema}.{table_name}"

        optimize_sql = f"OPTIMIZE {full_table}"
        if zorder_by:
            optimize_sql += f" ZORDER BY ({', '.join(zorder_by)})"

        spark.sql(optimize_sql)

    def vacuum_table(self, catalog: str, schema: str, table_name: str,
                     retention_hours: int = 168) -> None:
        """Remove old file versions no longer needed for time travel."""
        spark = self.get_session()
        full_table = f"{catalog}.{schema}.{table_name}"
        spark.sql(f"VACUUM {full_table} RETAIN {retention_hours} HOURS")

    def get_table_history(self, catalog: str, schema: str,
                          table_name: str) -> DataFrame:
        """Get the version history of a Delta table."""
        spark = self.get_session()
        full_table = f"{catalog}.{schema}.{table_name}"
        return spark.sql(f"DESCRIBE HISTORY {full_table}")

    def get_session(self) -> SparkSession:
        """Get the current SparkSession, creating it if needed."""
        global _spark
        if _spark is None:
            return self.create_session()
        return _spark

    def stop(self) -> None:
        """Stop the SparkSession."""
        global _spark
        if _spark is not None and not self.is_databricks:
            _spark.stop()
            _spark = None


# ---------------------------------------------------------------------------
# Module-level convenience functions
# ---------------------------------------------------------------------------

def get_spark(app_name: Optional[str] = None) -> SparkSession:
    """Get or create the global SparkSession."""
    manager = SparkManager(app_name)
    return manager.get_session()


def stop_spark() -> None:
    """Stop the global SparkSession."""
    manager = SparkManager()
    manager.stop()

"""Spark session management for Semantic Medallion Architecture."""
from spark.spark_manager import SparkManager, get_spark, stop_spark

__all__ = ["SparkManager", "get_spark", "stop_spark"]

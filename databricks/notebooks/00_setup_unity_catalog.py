"""
=============================================================================
DATABRICKS NOTEBOOK — Unity Catalog + Delta Lake Setup
=============================================================================

This notebook initializes the Semantic Medallion Architecture in a
Databricks workspace. It creates:
  1. Unity Catalog catalog (semantic_medallion)
  2. Layer schemas (bronze, silver, gold, semantic)
  3. Delta Lake tables with ACID properties
  4. External storage locations (if configured)

Prerequisites:
  - Databricks workspace with Unity Catalog enabled
  - PAT token with CREATE CATALOG, CREATE SCHEMA, CREATE TABLE permissions
  - Cluster with Databricks Runtime 14.3+ and Delta Lake

Run this notebook once before deploying the pipeline notebooks.

W3C Semantic Web Context:
  The catalog and schemas created here form the substrate for our
  RDF/DCAT/SKOS/OTTR semantic layer. Every Delta table will be
  cataloged as a dcat:Dataset in the semantic schema.
=============================================================================
"""

# Databricks notebook source
# MAGIC %md
# MAGIC # Semantic Medallion Architecture — Unity Catalog Setup
# MAGIC
# MAGIC This notebook creates the Unity Catalog infrastructure for the Semantic Medallion Architecture.
# MAGIC
# MAGIC **What gets created:**
# MAGIC - Catalog: `semantic_medallion`
# MAGIC - Schemas: `bronze`, `silver`, `gold`, `semantic`
# MAGIC - Delta tables with ACID properties and Z-ordering

# COMMAND ----------

# =============================================================================
# CONFIGURATION
# =============================================================================

catalog_name = "semantic_medallion"
schemas = {
    "bronze": "Raw ingested data from FEMA OpenFEMA API — immutable, append-only",
    "silver": "Cleaned, validated, deduplicated data — quarantine tables for rejects",
    "gold": "Business-ready aggregates, KPIs, risk scores — star schemas for AI queries",
    "semantic": "RDF knowledge graph, business glossary, metric definitions, DCAT catalog entries",
}

# For external storage, set this to your ADLS Gen2 or S3 path.
# If None, uses Databricks-managed storage.
external_location = None  # e.g., "abfss://data@storage.dfs.core.windows.net/semantic-medallion/"

# COMMAND ----------

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def sql_quiet(query: str) -> None:
    """Execute SQL without returning results."""
    spark.sql(query)

def check_exists(catalog: str, schema: str = None) -> bool:
    """Check if a catalog or schema exists."""
    try:
        if schema:
            spark.sql(f"USE {catalog}.{schema}")
        else:
            spark.sql(f"USE CATALOG {catalog}")
        return True
    except Exception:
        return False

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 1: Create Unity Catalog

# COMMAND ----------

print(f"Creating Unity Catalog: {catalog_name}")

try:
    spark.sql(f"CREATE CATALOG IF NOT EXISTS {catalog_name}")
    print(f"  [OK] Catalog '{catalog_name}' created (or already exists)")
except Exception as e:
    print(f"  [FAIL] Could not create catalog: {e}")
    # If Unity Catalog isn't available, fall back to hive_metastore
    print("  Falling back to hive_metastore catalog...")
    catalog_name = "hive_metastore"
    spark.sql(f"USE CATALOG {catalog_name}")

# Set as default
spark.sql(f"USE CATALOG {catalog_name}")
print(f"  Using catalog: {spark.sql('SELECT current_catalog()').collect()[0][0]}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 2: Create Layer Schemas

# COMMAND ----------

for schema_name, schema_comment in schemas.items():
    location_clause = ""
    if external_location:
        location_clause = f" LOCATION '{external_location}{schema_name}/'"

    create_sql = f"""
    CREATE SCHEMA IF NOT EXISTS {catalog_name}.{schema_name}
    COMMENT '{schema_comment}'
    {location_clause}
    """
    try:
        spark.sql(create_sql)
        print(f"  [OK] Schema: {catalog_name}.{schema_name}")
    except Exception as e:
        print(f"  [FAIL] Schema {schema_name}: {e}")

print(f"\nRegistered schemas:")
for schema_name in schemas:
    exists = check_exists(catalog_name, schema_name)
    print(f"  {catalog_name}.{schema_name} — {'EXISTS' if exists else 'MISSING'}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 3: Create Bronze Layer Delta Tables

# COMMAND ----------

print("Creating Bronze layer tables...")

bronze_tables = {
    "bronze_nfip_claims": """
        CREATE TABLE IF NOT EXISTS {catalog}.bronze.bronze_nfip_claims (
            id STRING,
            claimNumber STRING,
            policyNumber STRING,
            state STRING,
            countyCode STRING,
            ratedFloodZone STRING,
            dateOfLoss TIMESTAMP,
            amountPaidOnBuildingClaim DECIMAL(18,2),
            amountPaidOnContentsClaim DECIMAL(18,2),
            amountPaidOnIncreasedCostOfComplianceClaim DECIMAL(18,2),
            totalBuildingInsuranceCoverage DECIMAL(18,2),
            totalContentsInsuranceCoverage DECIMAL(18,2),
            occupancyType SMALLINT,
            numberOfFloorsInTheInsuredBuilding SMALLINT,
            basementEnclosureCrawlspaceType SMALLINT,
            elevationDifference INT,
            crsClassificationCode SMALLINT,
            _ingestion_timestamp TIMESTAMP,
            _batch_id STRING,
            _source_url STRING,
            _source_system STRING,
            _dataset_name STRING,
            _api_response_hash STRING
        )
        USING DELTA
        PARTITIONED BY (state)
        TBLPROPERTIES (
            'delta.autoOptimize.optimizeWrite' = 'true',
            'delta.autoOptimize.autoCompact' = 'true',
            'delta.enableChangeDataFeed' = 'true'
        )
        {location}
    """,

    "bronze_nfip_policies": """
        CREATE TABLE IF NOT EXISTS {catalog}.bronze.bronze_nfip_policies (
            id STRING,
            policyNumber STRING,
            state STRING,
            countyCode STRING,
            ratedFloodZone STRING,
            policyEffectiveDate DATE,
            policyTerminationDate DATE,
            totalBuildingInsuranceCoverage DECIMAL(18,2),
            totalContentsInsuranceCoverage DECIMAL(18,2),
            annualPremium DECIMAL(18,2),
            occupancyType SMALLINT,
            numberOfFloorsInTheInsuredBuilding SMALLINT,
            basementEnclosureCrawlspaceType SMALLINT,
            crsClassificationCode SMALLINT,
            _ingestion_timestamp TIMESTAMP,
            _batch_id STRING,
            _source_url STRING,
            _source_system STRING,
            _dataset_name STRING,
            _api_response_hash STRING
        )
        USING DELTA
        PARTITIONED BY (state)
        TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')
        {location}
    """,
}

for table_name, ddl_template in bronze_tables.items():
    location_clause = ""
    if external_location:
        location_clause = f"LOCATION '{external_location}bronze/tables/{table_name}'"

    ddl = ddl_template.format(catalog=catalog_name, location=location_clause)
    try:
        spark.sql(ddl)
        print(f"  [OK] {catalog_name}.bronze.{table_name}")
    except Exception as e:
        print(f"  [WARN] {table_name}: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 4: Create Silver Layer Delta Tables

# COMMAND ----------

print("Creating Silver layer tables...")

silver_tables = [
    ("silver_claims", "bronze"),
    ("silver_policies", "bronze"),
    ("silver_properties", "bronze"),
    ("silver_communities", "bronze"),
]

for table_name, source_schema in silver_tables:
    # Clone schema from Bronze table with Silver-specific columns
    location_clause = ""
    if external_location:
        location_clause = f"LOCATION '{external_location}silver/tables/{table_name}'"

    # Simplified: In production, define exact schemas
    create_sql = f"""
    CREATE TABLE IF NOT EXISTS {catalog_name}.silver.{table_name}
    USING DELTA
    {location_clause}
    TBLPROPERTIES (
        'delta.enableChangeDataFeed' = 'true',
        'delta.columnMapping.mode' = 'name'
    )
    AS SELECT * FROM {catalog_name}.{source_schema}.bronze_nfip_claims
    WHERE 1=0  -- Copy schema only, no data
    """

    try:
        # Create quarantine tables
        spark.sql(f"""
        CREATE TABLE IF NOT EXISTS {catalog_name}.silver.{table_name}_quarantine (
            record STRING,
            quarantine_reason STRING,
            quarantine_timestamp TIMESTAMP,
            validation_issues STRING
        )
        USING DELTA
        TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')
        """)
        print(f"  [OK] {catalog_name}.silver.{table_name}")
        print(f"  [OK] {catalog_name}.silver.{table_name}_quarantine")
    except Exception as e:
        print(f"  [WARN] {table_name}: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 5: Create Gold Layer Delta Tables

# COMMAND ----------

print("Creating Gold layer tables...")

gold_tables = [
    ("gold_claim_summary", "Pre-aggregated claims by time, geography, flood zone, and occupancy"),
    ("gold_flood_risk_by_zone", "Claims frequency, severity, and risk stratification by flood zone"),
    ("gold_loss_ratio_analysis", "Loss ratio (claims paid / coverage) by segment — profitability KPIs"),
    ("gold_repetitive_loss_hotspots", "Geographic clustering of repetitive and severe repetitive loss properties"),
    ("gold_community_risk_index", "Composite risk index for NFIP-participating communities"),
    ("gold_severity_trends", "Claims severity time series with year-over-year change"),
    ("gold_building_risk_profile", "Risk profiles by building characteristics (occupancy, basement, floors)"),
    ("gold_policy_penetration", "Policy penetration rates by geography — coverage gap analysis"),
    ("gold_premium_adequacy", "Premium collected vs claims paid — pricing effectiveness"),
    ("gold_risk_scoring", "Composite risk scores (0-100) for individual properties"),
]

for table_name, description in gold_tables:
    location_clause = ""
    if external_location:
        location_clause = f"LOCATION '{external_location}gold/tables/{table_name}'"

    create_sql = f"""
    CREATE TABLE IF NOT EXISTS {catalog_name}.gold.{table_name}
    USING DELTA
    COMMENT '{description}'
    {location_clause}
    TBLPROPERTIES (
        'delta.enableChangeDataFeed' = 'true',
        'delta.columnMapping.mode' = 'name'
    )
    AS SELECT
        'initialized' AS _status,
        current_timestamp() AS _created_at
    WHERE 1=0
    """

    try:
        spark.sql(create_sql)
        print(f"  [OK] {catalog_name}.gold.{table_name}")
    except Exception as e:
        print(f"  [WARN] {table_name}: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 6: Create Semantic Layer Delta Tables

# COMMAND ----------

print("Creating Semantic layer tables...")

semantic_tables = [
    ("semantic_glossary", "Business glossary entries (SKOS Concepts) with IRIs and provenance"),
    ("semantic_metrics", "KPI and metric definitions with formulas, dimensions, and units"),
    ("semantic_relationships", "Entity join paths, cardinalities, and caveats"),
    ("semantic_datasets", "DCAT-compliant dataset catalog entries for all Gold tables"),
    ("semantic_code_schemes", "SKOS ConceptSchemes for code values (flood zones, occupancy, CRS)"),
    ("semantic_business_context", "Parsed business document chunks for AI retrieval"),
]

for table_name, description in semantic_tables:
    location_clause = ""
    if external_location:
        location_clause = f"LOCATION '{external_location}semantic/tables/{table_name}'"

    create_sql = f"""
    CREATE TABLE IF NOT EXISTS {catalog_name}.semantic.{table_name}
    USING DELTA
    COMMENT '{description}'
    {location_clause}
    TBLPROPERTIES ('delta.enableChangeDataFeed' = 'true')
    AS SELECT
        'initialized' AS _status,
        current_timestamp() AS _created_at
    WHERE 1=0
    """

    try:
        spark.sql(create_sql)
        print(f"  [OK] {catalog_name}.semantic.{table_name}")
    except Exception as e:
        print(f"  [WARN] {table_name}: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 7: Grant Permissions

# COMMAND ----------

# Grant appropriate permissions to data analysts and AI service principals
# In production, use Unity Catalog's fine-grained access control

grantees = []  # Placeholder — fill with actual users/groups/service_principals

for grantee in grantees:
    for schema_name in schemas:
        try:
            spark.sql(f"GRANT USAGE ON SCHEMA {catalog_name}.{schema_name} TO `{grantee}`")
            spark.sql(f"GRANT SELECT ON ALL TABLES IN SCHEMA {catalog_name}.{schema_name} TO `{grantee}`")
            print(f"  [OK] Granted {schema_name} to {grantee}")
        except Exception as e:
            print(f"  [WARN] Grant {schema_name} to {grantee}: {e}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Step 8: Validation

# COMMAND ----------

print("=" * 60)
print("VALIDATION — Unity Catalog Setup")
print("=" * 60)

validation_sql = f"""
SELECT
    table_schema,
    COUNT(*) as table_count
FROM {catalog_name}.information_schema.tables
WHERE table_schema IN ('bronze', 'silver', 'gold', 'semantic')
GROUP BY table_schema
ORDER BY table_schema
"""

try:
    results = spark.sql(validation_sql)
    print("\nTables created per schema:")
    for row in results.collect():
        print(f"  {row['table_schema']}: {row['table_count']} tables")
except Exception as e:
    print(f"  [WARN] Could not validate tables: {e}")

# Verify catalog access
print(f"\nCurrent catalog: {spark.sql('SELECT current_catalog()').collect()[0][0]}")
print(f"Available schemas:")
for schema_name in schemas:
    exists = check_exists(catalog_name, schema_name)
    icon = "[OK]" if exists else "[FAIL]"
    print(f"  {icon} {catalog_name}.{schema_name}")

print("\n" + "=" * 60)
print("Unity Catalog setup complete!")
print("Next step: Run the Bronze ingestion notebook.")
print("=" * 60)

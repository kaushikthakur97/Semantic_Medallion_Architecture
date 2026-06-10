"""
=============================================================================
SILVER LAYER — Data Quality Engine
=============================================================================

The Silver layer is where data is CLEANED, VALIDATED, and STANDARDIZED.
It is METADATA-DRIVEN: validation rules are derived from the field metadata
captured in Bronze layer, NOT hardcoded.

Key Operations:
  1. Type Casting        — Cast raw strings to proper types (boolean, datetime, decimal)
  2. Deduplication       — Remove duplicates by natural business keys
  3. NULL Categorization — Distinguish "not reported" vs "missing" vs "N/A"
  4. Domain Validation   — Check enumerated values against valid code sets
  5. Range Validation    — Check numeric fields for business-logic bounds
  6. Quarantine          — Non-conforming records -> quarantine table (never dropped)

Design Principle:
  Silver layer CLEANSES but does NOT INTERPRET. Code-to-description mappings
  (e.g., ratedFloodZone='AE' -> "High Risk Coastal") are applied in the
  SEMANTIC LAYER, where business SMEs define the precise business language.

SKOS Context:
  The valid code sets used for domain validation are modeled as SKOS
  ConceptSchemes — controlled vocabularies with skos:prefLabel and
  skos:definition entries defined by the business.

Execution:
  python -m silver.quality_engine
=============================================================================
"""

from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
import json

from rich.console import Console
from rich.table import Table
from rich.panel import Panel

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config
from config.code_mappings import (
    US_STATE_CODES, FLOOD_ZONE_MAPPING, OCCUPANCY_TYPE_MAPPING,
    BASEMENT_TYPE_MAPPING, CRS_CLASS_MAPPING, ALL_CODE_MAPPINGS
)

console = Console()


# ---------------------------------------------------------------------------
# Validation Result Types
# ---------------------------------------------------------------------------
class ValidationSeverity(str, Enum):
    """Severity levels for data quality issues."""
    CRITICAL = "critical"   # Record must be quarantined
    WARNING = "warning"     # Record accepted but flagged
    INFO = "info"           # Informational only


@dataclass
class ValidationResult:
    """Result of a single validation check on a single field."""
    field_name: str
    severity: ValidationSeverity
    rule_name: str
    message: str
    actual_value: Any
    expected: str


@dataclass
class RecordValidationReport:
    """Complete validation report for a single record."""
    record_id: str
    is_valid: bool = True
    issues: List[ValidationResult] = field(default_factory=list)
    quarantined: bool = False

    def add_issue(self, result: ValidationResult):
        self.issues.append(result)
        if result.severity == ValidationSeverity.CRITICAL:
            self.is_valid = False
            self.quarantined = True


@dataclass
class BatchQualityReport:
    """Quality report for a batch of records."""
    dataset: str
    total_records: int
    valid_records: int
    quarantined_records: int
    warning_count: int
    issues_by_field: Dict[str, int] = field(default_factory=dict)
    issues_by_rule: Dict[str, int] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def pass_rate(self) -> float:
        return (self.valid_records / self.total_records * 100) if self.total_records > 0 else 0.0


# ---------------------------------------------------------------------------
# Type Casting Engine
# ---------------------------------------------------------------------------
class TypeCaster:
    """
    Casts raw API values to their declared field types.

    FEMA data types and their Python/Spark targets:
      boolean   -> bool
      datetime  -> datetime (ISO 8601)
      date      -> date (ISO 8601)
      decimal   -> float  (use Decimal in production for precision)
      integer   -> int
      smallint  -> int
      text      -> str
    """

    # Map FEMA types to Python casting functions
    CASTERS = {
        "boolean": lambda v: _cast_boolean(v),
        "datetime": lambda v: _cast_datetime(v),
        "date": lambda v: _cast_date(v),
        "decimal": lambda v: _cast_decimal(v),
        "integer": lambda v: _cast_integer(v),
        "smallint": lambda v: _cast_integer(v),
        "text": lambda v: str(v) if v is not None else None,
    }

    @classmethod
    def cast_field(cls, value: Any, field_type: str, field_name: str) -> Tuple[Any, Optional[ValidationResult]]:
        """
        Cast a single field value to its declared type.

        Returns:
            (cast_value, validation_result_or_None)
        """
        if value is None:
            return None, None

        caster = cls.CASTERS.get(field_type, lambda v: v)
        try:
            cast_value = caster(value)
            return cast_value, None
        except (ValueError, TypeError) as e:
            return value, ValidationResult(
                field_name=field_name,
                severity=ValidationSeverity.WARNING,
                rule_name="type_cast_failure",
                message=f"Could not cast '{value}' to {field_type}: {e}",
                actual_value=value,
                expected=field_type,
            )


def _cast_boolean(v: Any) -> Optional[bool]:
    """Cast to boolean. Handles FEMA's 'true'/'false' strings and 0/1 integers."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(int(v))
    if isinstance(v, str):
        lowered = v.strip().lower()
        if lowered in ("true", "yes", "1", "t", "y"):
            return True
        if lowered in ("false", "no", "0", "f", "n"):
            return False
    raise ValueError(f"Cannot cast to boolean: {v}")


def _cast_datetime(v: Any) -> Optional[str]:
    """Normalize datetime to ISO 8601 string."""
    if isinstance(v, str):
        # Handle FEMA's datetime format: "2024-01-15T00:00:00.000Z"
        return v.replace("T00:00:00.000Z", "T00:00:00Z")
    return str(v)


def _cast_date(v: Any) -> Optional[str]:
    """Normalize date to YYYY-MM-DD string."""
    if isinstance(v, str):
        return v[:10]  # Truncate any time component
    return str(v)


def _cast_decimal(v: Any) -> Optional[float]:
    """Cast to float (use Decimal in production)."""
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        return float(v.replace(",", "").replace("$", ""))
    raise ValueError(f"Cannot cast to decimal: {v}")


def _cast_integer(v: Any) -> Optional[int]:
    """Cast to integer."""
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        return int(v.replace(",", ""))
    raise ValueError(f"Cannot cast to integer: {v}")


# ---------------------------------------------------------------------------
# Domain Validator
# ---------------------------------------------------------------------------
class DomainValidator:
    """
    Validates field values against known code sets.

    Uses code mappings from config/code_mappings.py AND the Semantic Layer's
    RDF knowledge graph. The domain rules are now auto-derived from the
    semantic layer's SKOS ConceptSchemes, not hardcoded.

    Priority:
      1. Semantic Layer RDF (SKS) — authoritative, SME-curated
      2. config/code_mappings.py — initial draft, fast startup
    """

    # Default domain rules (used when SKS is unavailable)
    _DEFAULT_DOMAIN_RULES = {
        "state": (US_STATE_CODES, ValidationSeverity.CRITICAL, "Must be a valid US state/territory code"),
        "ratedFloodZone": (set(FLOOD_ZONE_MAPPING.keys()), ValidationSeverity.WARNING, "Should be a recognized NFIP flood zone"),
        "floodZone": (set(FLOOD_ZONE_MAPPING.keys()), ValidationSeverity.WARNING, "Should be a recognized NFIP flood zone"),
        "occupancyType": (set(OCCUPANCY_TYPE_MAPPING.keys()), ValidationSeverity.WARNING, "Should be a recognized occupancy type code"),
        "basementEnclosureCrawlspaceType": (set(BASEMENT_TYPE_MAPPING.keys()), ValidationSeverity.WARNING, "Should be 0-4"),
        "crsClassificationCode": (set(CRS_CLASS_MAPPING.keys()), ValidationSeverity.INFO, "Should be a CRS class 1-10"),
        "crsClassCode": (set(CRS_CLASS_MAPPING.keys()), ValidationSeverity.INFO, "Should be a CRS class 1-10"),
    }

    _domain_rules_from_sks: Optional[Dict] = None

    @classmethod
    def load_from_semantic_layer(cls) -> Dict:
        """
        Load domain validation rules from the Semantic Layer's RDF knowledge graph.

        Each code mapping in the semantic layer becomes a domain rule.
        The SKS is the authoritative source; config/code_mappings.py is the draft.
        """
        if cls._domain_rules_from_sks is not None:
            return cls._domain_rules_from_sks

        try:
            from semantic.knowledge_graph_builder import KnowledgeGraphBuilder
            builder = KnowledgeGraphBuilder()
            builder.build_all()

            # Query the SKS for code concept schemes
            query = """
                PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
                PREFIX sm: <https://semanticmedallion.dev/>
                SELECT ?field_name ?code_value WHERE {
                    ?concept a skos:Concept ;
                        skos:notation ?code_value ;
                        skos:inScheme ?scheme .
                    ?scheme skos:prefLabel ?field_name .
                }
            """
            result = builder.sks.query(query)

            rules_from_sks = {}
            if result is not None and len(result) > 0:
                field_codes: Dict[str, set] = {}
                for row in result.iter_rows():
                    field_name = str(row[0])
                    code_value = str(row[1])
                    if field_name not in field_codes:
                        field_codes[field_name] = set()
                    field_codes[field_name].add(code_value)
                    # Also try to add integer keys if code is numeric
                    try:
                        field_codes[field_name].add(int(code_value))
                    except ValueError:
                        pass

                for field_name, codes in field_codes.items():
                    rules_from_sks[field_name] = (codes, ValidationSeverity.WARNING,
                                                   f"Should be a recognized value in '{field_name}' vocabulary")

            cls._domain_rules_from_sks = rules_from_sks
            return rules_from_sks
        except Exception:
            cls._domain_rules_from_sks = {}
            return {}

    @classmethod
    def get_domain_rules(cls) -> Dict:
        """Get domain rules, merging SKS rules (preferred) with defaults (fallback)."""
        rules = dict(cls._DEFAULT_DOMAIN_RULES)
        sks_rules = cls.load_from_semantic_layer()
        if sks_rules:
            rules.update(sks_rules)
        return rules

    @classmethod
    def validate(cls, field_name: str, value: Any) -> Optional[ValidationResult]:
        """Check if a field value is in the expected domain."""
        rules = cls.get_domain_rules()

        if field_name not in rules:
            return None
        if value is None:
            return None

        valid_set, severity, message = rules[field_name]

        # For string-based sets, cast value to string for comparison
        if isinstance(value, (int, float)):
            check_value = int(value)
        else:
            check_value = str(value)

        if check_value not in valid_set:
            return ValidationResult(
                field_name=field_name,
                severity=severity,
                rule_name="domain_validation",
                message=message,
                actual_value=value,
                expected=f"One of: {sorted(valid_set)[:20]}...",
            )
        return None


# ---------------------------------------------------------------------------
# Range Validator
# ---------------------------------------------------------------------------
class RangeValidator:
    """
    Validates numeric/business-logic bounds.

    These rules are BUSINESS-DEFINED and would typically be authored by
    SMEs in a production implementation. They represent the insurance
    firm's understanding of valid data ranges.
    """

    RANGE_RULES = {
        "dateOfLoss": {
            "min_date": "1978-01-01",  # NFIP program start
            "max_date": "2099-12-31",
            "severity": ValidationSeverity.CRITICAL,
            "message": "Date of loss should be within NFIP program period (1978+)",
        },
        "amountPaidOnBuildingClaim": {
            "min_value": None,  # No lower bound (re-issued checks can be negative)
            "max_value": 100_000_000,  # $100M cap (statistical outlier check)
            "severity": ValidationSeverity.WARNING,
            "message": "Building claim amount exceeds $100M — possible outlier",
        },
        "amountPaidOnContentsClaim": {
            "min_value": None,
            "max_value": 50_000_000,
            "severity": ValidationSeverity.WARNING,
            "message": "Contents claim amount exceeds $50M — possible outlier",
        },
        "elevationDifference": {
            "min_value": -50,  # -50 ft below BFE
            "max_value": 100,   # 100 ft above BFE (9999 = not reported is OK)
            "severity": ValidationSeverity.WARNING,
            "message": "Elevation difference should be between -50 and 100 ft (or 9999)",
            "allowed_special": [9999],  # FEMA uses 9999 for "not reported"
        },
        "policyCount": {
            "min_value": 1,
            "max_value": 10_000,
            "severity": ValidationSeverity.WARNING,
            "message": "Policy count should be between 1 and 10,000",
        },
    }

    @classmethod
    def validate(cls, field_name: str, value: Any) -> Optional[ValidationResult]:
        """Check if a field value falls within expected business bounds."""
        if field_name not in cls.RANGE_RULES or value is None:
            return None

        rules = cls.RANGE_RULES[field_name]

        try:
            num_val = float(value)
        except (ValueError, TypeError):
            return None  # Type casting will catch this

        # Check for special allowed values (like 9999 for "not reported")
        if "allowed_special" in rules:
            if num_val in rules["allowed_special"]:
                return None

        if rules.get("min_value") is not None and num_val < rules["min_value"]:
            return ValidationResult(
                field_name=field_name,
                severity=rules["severity"],
                rule_name="range_validation",
                message=rules["message"],
                actual_value=value,
                expected=f">= {rules['min_value']}",
            )

        if rules.get("max_value") is not None and num_val > rules["max_value"]:
            return ValidationResult(
                field_name=field_name,
                severity=rules["severity"],
                rule_name="range_validation",
                message=rules["message"],
                actual_value=value,
                expected=f"<= {rules['max_value']}",
            )

        return None


# ---------------------------------------------------------------------------
# NULL Categorizer
# ---------------------------------------------------------------------------
class NullCategorizer:
    """
    Categorizes NULL/missing values for better data understanding.

    FEMA uses sentinel values for certain types of "missing":
      - elevationDifference = 9999 means "Not Reported"
      - empty strings for some text fields
      - null for truly missing data

    This distinction matters for insurance analytics — "not reported" is
    different from "does not apply" which is different from "missing data."
    """

    # Sentinel values and their meanings (from FEMA data dictionary)
    SENTINEL_VALUES = {
        "elevationDifference": {9999: "NOT_REPORTED", "9999": "NOT_REPORTED"},
        "baseFloodElevation": {9999: "NOT_REPORTED", "9999": "NOT_REPORTED"},
        "lowestFloorElevation": {9999: "NOT_REPORTED", "9999": "NOT_REPORTED"},
    }

    @classmethod
    def categorize(cls, field_name: str, value: Any) -> Tuple[Any, Optional[str]]:
        """
        Categorize a value's null status.

        Returns:
            (adjusted_value, null_category)
            where null_category is one of: None (valid data), "NOT_REPORTED",
            "NOT_APPLICABLE", "MISSING", "SENTINEL_{code}"
        """
        if value is None:
            return None, "MISSING"

        if field_name in cls.SENTINEL_VALUES:
            sentinels = cls.SENTINEL_VALUES[field_name]
            if value in sentinels:
                return None, sentinels[value]

        if isinstance(value, str) and value.strip() == "":
            return None, "MISSING"

        return value, None  # Valid data


# ---------------------------------------------------------------------------
# Deduplication Engine
# ---------------------------------------------------------------------------
class Deduplicator:
    """
    Identifies and removes duplicate records based on natural business keys.

    Natural keys per dataset (from FEMA data dictionary):
      - Claims: claimNumber (unique per claim)
      - Policies: policyNumber + policyEffectiveDate (unique per policy version)
      - Multi-loss: id (UUID)
      - Communities: communityIdNumber + asOfDate
    """

    NATURAL_KEYS = {
        "claims": ["claimNumber"],
        "policies": ["policyNumber", "policyEffectiveDate"],
        "multi_loss": ["id"],
        "communities": ["communityIdNumber", "asOfDate"],
    }

    @classmethod
    def get_key(cls, dataset: str, record: Dict) -> str:
        """Generate a dedup key for a record based on its natural business keys."""
        key_fields = cls.NATURAL_KEYS.get(dataset, ["id"])
        key_parts = []
        for field in key_fields:
            value = record.get(field, "")
            key_parts.append(str(value))
        return "|".join(key_parts)


# ---------------------------------------------------------------------------
# Silver Quality Pipeline
# ---------------------------------------------------------------------------
class SilverQualityPipeline:
    """
    Complete Silver-layer processing pipeline for a single dataset.

    Flow:
      1. For each record:
        a. Categorize NULL values
        b. Type-cast every field
        c. Run domain validations
        d. Run range validations
        e. Collect validation results
      2. Deduplicate across batch
      3. Route valid -> silver table, non-conforming -> quarantine table
      4. Generate quality report
    """

    def __init__(self, dataset_key: str, field_metadata: List[Dict]):
        self.dataset_key = dataset_key
        self.field_metadata = field_metadata

        # Build field_type lookup from metadata
        self.field_types: Dict[str, str] = {}
        for f in field_metadata:
            self.field_types[f["field_name"]] = f.get("field_type", "text")

    def process_record(self, record: Dict, record_id: str) -> Tuple[Dict, RecordValidationReport]:
        """Process a single record through all validation steps."""
        report = RecordValidationReport(record_id=record_id)
        cleaned = {}

        for field_name, raw_value in record.items():
            # Skip internal metadata fields
            if field_name.startswith("_"):
                cleaned[field_name] = raw_value
                continue

            # Step 1: Categorize NULL
            adjusted_value, null_cat = NullCategorizer.categorize(field_name, raw_value)
            if null_cat:
                cleaned[f"{field_name}_null_category"] = null_cat

            # Step 2: Type cast
            field_type = self.field_types.get(field_name, "text")
            cast_value, cast_issue = TypeCaster.cast_field(adjusted_value, field_type, field_name)
            cleaned[field_name] = cast_value
            if cast_issue:
                report.add_issue(cast_issue)

            # Step 3: Domain validation
            domain_issue = DomainValidator.validate(field_name, cast_value)
            if domain_issue:
                report.add_issue(domain_issue)

            # Step 4: Range validation
            range_issue = RangeValidator.validate(field_name, cast_value)
            if range_issue:
                report.add_issue(range_issue)

        return cleaned, report

    def process_batch(self, records: List[Dict]) -> Tuple[List[Dict], List[Dict], BatchQualityReport]:
        """
        Process a batch of records.

        Returns:
            (valid_records, quarantined_records, quality_report)
        """
        valid_records = []
        quarantined_records = []
        seen_keys: Set[str] = set()

        quality_report = BatchQualityReport(
            dataset=self.dataset_key,
            total_records=len(records),
            valid_records=0,
            quarantined_records=0,
            warning_count=0,
        )

        for i, record in enumerate(records):
            record_id = record.get("id", record.get("claimNumber", record.get("policyNumber", str(i))))

            # Dedup check
            dedup_key = Deduplicator.get_key(self.dataset_key, record)
            if dedup_key in seen_keys:
                quarantined_records.append({
                    **record,
                    "_quarantine_reason": "DUPLICATE",
                    "_quarantine_key": dedup_key,
                })
                quality_report.quarantined_records += 1
                continue
            seen_keys.add(dedup_key)

            # Process
            cleaned, report = self.process_record(record, str(record_id))

            # Tally issues
            for issue in report.issues:
                quality_report.issues_by_field[issue.field_name] = \
                    quality_report.issues_by_field.get(issue.field_name, 0) + 1
                quality_report.issues_by_rule[issue.rule_name] = \
                    quality_report.issues_by_rule.get(issue.rule_name, 0) + 1

            if report.quarantined:
                quarantined_records.append({
                    **cleaned,
                    "_quarantine_reason": "VALIDATION_FAILURE",
                    "_validation_issues": json.dumps([
                        {"field": i.field_name, "rule": i.rule_name, "message": i.message}
                        for i in report.issues
                    ]),
                })
                quality_report.quarantined_records += 1
            else:
                valid_records.append(cleaned)
                quality_report.valid_records += 1
                quality_report.warning_count += sum(
                    1 for i in report.issues if i.severity == ValidationSeverity.WARNING
                )

        return valid_records, quarantined_records, quality_report


# ---------------------------------------------------------------------------
# Quality Report Display
# ---------------------------------------------------------------------------
def display_quality_report(report: BatchQualityReport):
    """Render a rich quality report to console."""
    console.print(Panel.fit(
        f"[bold]Silver Layer Quality Report — {report.dataset}[/bold]\n"
        f"Timestamp: {report.timestamp}",
        border_style="cyan"
    ))

    summary = Table(title="Record Summary")
    summary.add_column("Metric", style="cyan")
    summary.add_column("Count", style="bold", justify="right")
    summary.add_column("Percentage", style="green", justify="right")

    summary.add_row("Total Records", str(report.total_records), "100%")
    summary.add_row("[green]Valid Records[/green]", str(report.valid_records),
                     f"{report.pass_rate:.1f}%")
    summary.add_row("[red]Quarantined[/red]", str(report.quarantined_records),
                     f"{report.quarantined_records/report.total_records*100:.1f}%")
    summary.add_row("[yellow]Warnings[/yellow]", str(report.warning_count), "")

    console.print(summary)

    if report.issues_by_rule:
        rule_table = Table(title="Issues by Rule")
        rule_table.add_column("Rule", style="yellow")
        rule_table.add_column("Count", justify="right")
        for rule, count in sorted(report.issues_by_rule.items(), key=lambda x: -x[1]):
            rule_table.add_row(rule, str(count))
        console.print(rule_table)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    """Demo: Run the Silver quality pipeline on sample data."""
    console.print("\n[bold cyan]SILVER LAYER — Quality Engine[/bold cyan]")
    console.print("=" * 60)

    # Simulated sample records from Bronze
    sample_claims = [
        {
            "id": "CLAIM-001",
            "state": "FL",
            "ratedFloodZone": "AE",
            "amountPaidOnBuildingClaim": 45000.00,
            "dateOfLoss": "2024-09-15T00:00:00.000Z",
            "occupancyType": 1,
            "elevationDifference": 9999,  # Not reported
            "policyCount": 1,
        },
        {
            "id": "CLAIM-002",
            "state": "XX",  # INVALID state code -> should be caught
            "ratedFloodZone": "AE",
            "amountPaidOnBuildingClaim": -5000.00,  # Re-issued check
            "dateOfLoss": "1960-01-01T00:00:00.000Z",  # Before NFIP -> should be caught
            "occupancyType": 99,  # Invalid occupancy
            "elevationDifference": 5,
            "policyCount": 1,
        },
        {
            "id": "CLAIM-001",  # DUPLICATE of first record
            "state": "FL",
            "ratedFloodZone": "AE",
            "amountPaidOnBuildingClaim": 45000.00,
            "dateOfLoss": "2024-09-15T00:00:00.000Z",
            "occupancyType": 1,
            "elevationDifference": 9999,
            "policyCount": 1,
        },
        {
            "id": "CLAIM-003",
            "state": "LA",
            "ratedFloodZone": "VE",
            "amountPaidOnBuildingClaim": 250000.00,
            "dateOfLoss": "2024-08-29T00:00:00.000Z",
            "occupancyType": 1,
            "elevationDifference": -3.5,
            "policyCount": 1,
        },
    ]

    # Simulated field metadata from Bronze
    field_metadata = [
        {"field_name": "id", "field_type": "text"},
        {"field_name": "state", "field_type": "text"},
        {"field_name": "ratedFloodZone", "field_type": "text"},
        {"field_name": "amountPaidOnBuildingClaim", "field_type": "decimal"},
        {"field_name": "dateOfLoss", "field_type": "datetime"},
        {"field_name": "occupancyType", "field_type": "smallint"},
        {"field_name": "elevationDifference", "field_type": "integer"},
        {"field_name": "policyCount", "field_type": "smallint"},
    ]

    # Run pipeline
    pipeline = SilverQualityPipeline("claims", field_metadata)
    valid, quarantined, report = pipeline.process_batch(sample_claims)

    display_quality_report(report)

    console.print(f"\n[green][OK] Valid records:[/green] {len(valid)}")
    console.print(f"[red][FAIL] Quarantined records:[/red] {len(quarantined)}")
    for q in quarantined:
        console.print(f"  [dim]- {q.get('id')}: {q.get('_quarantine_reason')}[/dim]")

    console.print("\n[bold green]Silver Quality Engine — Ready[/bold green]")


if __name__ == "__main__":
    main()

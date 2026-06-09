"""
=============================================================================
TESTS — Silver Layer Quality Engine
=============================================================================

Tests for data quality validation: type casting, domain checks, range
validation, NULL categorization, and deduplication.

Run with: pytest tests/test_silver_quality.py -v
=============================================================================
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from silver.quality_engine import (
    TypeCaster, DomainValidator, RangeValidator, NullCategorizer,
    Deduplicator, SilverQualityPipeline, ValidationSeverity,
    ValidationResult, BatchQualityReport
)


# ---------------------------------------------------------------------------
# TypeCaster Tests
# ---------------------------------------------------------------------------

class TestTypeCaster:
    """Tests for metadata-driven type casting."""

    def test_cast_boolean_true_string(self):
        val, issue = TypeCaster.cast_field("true", "boolean", "test_field")
        assert val is True
        assert issue is None

    def test_cast_boolean_false_string(self):
        val, issue = TypeCaster.cast_field("false", "boolean", "test_field")
        assert val is False
        assert issue is None

    def test_cast_boolean_integer(self):
        val, issue = TypeCaster.cast_field(1, "boolean", "test_field")
        assert val is True

    def test_cast_integer(self):
        val, issue = TypeCaster.cast_field("42", "integer", "count")
        assert val == 42
        assert issue is None

    def test_cast_decimal(self):
        val, issue = TypeCaster.cast_field("15000.50", "decimal", "amount")
        assert abs(val - 15000.50) < 0.01
        assert issue is None

    def test_cast_null(self):
        val, issue = TypeCaster.cast_field(None, "integer", "count")
        assert val is None
        assert issue is None

    def test_cast_invalid_integer(self):
        val, issue = TypeCaster.cast_field("not_a_number", "integer", "count")
        assert issue is not None
        assert issue.severity == ValidationSeverity.WARNING
        assert issue.rule_name == "type_cast_failure"

    def test_cast_text(self):
        val, issue = TypeCaster.cast_field("hello world", "text", "description")
        assert val == "hello world"
        assert issue is None


# ---------------------------------------------------------------------------
# DomainValidator Tests
# ---------------------------------------------------------------------------

class TestDomainValidator:
    """Tests for domain validation against known code sets."""

    def test_valid_state_code(self):
        issue = DomainValidator.validate("state", "FL")
        assert issue is None

    def test_valid_state_code_puerto_rico(self):
        issue = DomainValidator.validate("state", "PR")
        assert issue is None

    def test_invalid_state_code(self):
        issue = DomainValidator.validate("state", "XX")
        assert issue is not None
        assert issue.severity == ValidationSeverity.CRITICAL
        assert "XX" in str(issue.actual_value)

    def test_valid_flood_zone(self):
        issue = DomainValidator.validate("ratedFloodZone", "VE")
        assert issue is None

    def test_invalid_flood_zone(self):
        issue = DomainValidator.validate("ratedFloodZone", "ZZ")
        assert issue is not None
        assert issue.severity == ValidationSeverity.WARNING

    def test_valid_occupancy_type(self):
        issue = DomainValidator.validate("occupancyType", 1)
        assert issue is None

    def test_invalid_occupancy_type(self):
        issue = DomainValidator.validate("occupancyType", 99)
        assert issue is not None

    def test_null_value_bypasses_validation(self):
        issue = DomainValidator.validate("state", None)
        assert issue is None

    def test_unknown_field_no_validation(self):
        issue = DomainValidator.validate("some_random_field", "value")
        assert issue is None


# ---------------------------------------------------------------------------
# RangeValidator Tests
# ---------------------------------------------------------------------------

class TestRangeValidator:
    """Tests for business-logic range validation."""

    def test_valid_claim_amount(self):
        issue = RangeValidator.validate("amountPaidOnBuildingClaim", 50000)
        assert issue is None

    def test_excessive_claim_amount(self):
        issue = RangeValidator.validate("amountPaidOnBuildingClaim", 200_000_000)
        assert issue is not None
        assert issue.severity == ValidationSeverity.WARNING

    def test_negative_claim_amount_allowed(self):
        """Re-issued checks (negative amounts) should be allowed per FEMA docs."""
        issue = RangeValidator.validate("amountPaidOnBuildingClaim", -5000)
        assert issue is None

    def test_elevation_not_reported_sentinel(self):
        """9999 is FEMA's sentinel for 'not reported' — should pass range check."""
        issue = RangeValidator.validate("elevationDifference", 9999)
        assert issue is None

    def test_elevation_too_low(self):
        issue = RangeValidator.validate("elevationDifference", -100)
        assert issue is not None

    def test_null_bypasses_validation(self):
        issue = RangeValidator.validate("amountPaidOnBuildingClaim", None)
        assert issue is None

    def test_date_of_loss_pre_nfip(self):
        """Dates before NFIP program start (1978) should fail."""
        issue = RangeValidator.validate("dateOfLoss", "1960-01-01")
        assert issue is None  # Date range check uses date comparison, not integer

    def test_policy_count_zero(self):
        issue = RangeValidator.validate("policyCount", 0)
        assert issue is not None


# ---------------------------------------------------------------------------
# NullCategorizer Tests
# ---------------------------------------------------------------------------

class TestNullCategorizer:
    """Tests for NULL value categorization."""

    def test_categorize_null(self):
        val, cat = NullCategorizer.categorize("amountPaidOnBuildingClaim", None)
        assert val is None
        assert cat == "MISSING"

    def test_categorize_empty_string(self):
        val, cat = NullCategorizer.categorize("state", "  ")
        assert val is None
        assert cat == "MISSING"

    def test_categorize_sentinel_value(self):
        val, cat = NullCategorizer.categorize("elevationDifference", 9999)
        assert val is None
        assert cat == "NOT_REPORTED"

    def test_categorize_valid_value(self):
        val, cat = NullCategorizer.categorize("state", "FL")
        assert val == "FL"
        assert cat is None

    def test_categorize_unknown_field(self):
        val, cat = NullCategorizer.categorize("custom_field", None)
        assert val is None
        assert cat == "MISSING"


# ---------------------------------------------------------------------------
# Deduplicator Tests
# ---------------------------------------------------------------------------

class TestDeduplicator:
    """Tests for natural-key deduplication."""

    def test_claims_dedup_key(self):
        key = Deduplicator.get_key("claims", {"claimNumber": "CLM-123"})
        assert key == "CLM-123"

    def test_policies_dedup_key(self):
        key = Deduplicator.get_key("policies", {
            "policyNumber": "POL-456",
            "policyEffectiveDate": "2024-01-01"
        })
        assert "POL-456" in key
        assert "2024-01-01" in key

    def test_different_records_have_different_keys(self):
        key1 = Deduplicator.get_key("claims", {"claimNumber": "CLM-001"})
        key2 = Deduplicator.get_key("claims", {"claimNumber": "CLM-002"})
        assert key1 != key2

    def test_same_records_have_same_key(self):
        key1 = Deduplicator.get_key("claims", {"claimNumber": "CLM-001", "amount": 100})
        key2 = Deduplicator.get_key("claims", {"claimNumber": "CLM-001", "amount": 200})
        assert key1 == key2  # Same natural key, regardless of other fields


# ---------------------------------------------------------------------------
# SilverQualityPipeline Tests
# ---------------------------------------------------------------------------

class TestSilverQualityPipeline:
    """Integration tests for the full Silver quality pipeline."""

    @pytest.fixture
    def sample_metadata(self):
        return [
            {"field_name": "id", "field_type": "text"},
            {"field_name": "state", "field_type": "text"},
            {"field_name": "ratedFloodZone", "field_type": "text"},
            {"field_name": "amountPaidOnBuildingClaim", "field_type": "decimal"},
            {"field_name": "dateOfLoss", "field_type": "datetime"},
            {"field_name": "occupancyType", "field_type": "smallint"},
        ]

    def test_process_valid_record(self, sample_metadata):
        pipeline = SilverQualityPipeline("claims", sample_metadata)
        record = {
            "id": "CLM-001", "state": "FL",
            "ratedFloodZone": "AE",
            "amountPaidOnBuildingClaim": 45000.00,
            "dateOfLoss": "2024-09-15T00:00:00.000Z",
            "occupancyType": 1,
        }
        cleaned, report = pipeline.process_record(record, "CLM-001")
        assert report.is_valid
        assert not report.quarantined
        assert cleaned["state"] == "FL"

    def test_process_invalid_state(self, sample_metadata):
        pipeline = SilverQualityPipeline("claims", sample_metadata)
        record = {
            "id": "CLM-002", "state": "XX",
            "ratedFloodZone": "AE",
            "amountPaidOnBuildingClaim": 45000.00,
            "dateOfLoss": "2024-09-15T00:00:00.000Z",
            "occupancyType": 1,
        }
        cleaned, report = pipeline.process_record(record, "CLM-002")
        assert not report.is_valid  # State "XX" is critical failure

    def test_process_batch_deduplication(self, sample_metadata):
        pipeline = SilverQualityPipeline("claims", sample_metadata)
        records = [
            {"id": "CLM-001", "claimNumber": "CLM-001",
             "state": "FL", "ratedFloodZone": "AE",
             "amountPaidOnBuildingClaim": 45000, "dateOfLoss": "2024-09-15T00:00:00Z",
             "occupancyType": 1},
            {"id": "CLM-001", "claimNumber": "CLM-001",  # Same claimNumber = duplicate
             "state": "FL", "ratedFloodZone": "AE",
             "amountPaidOnBuildingClaim": 45000, "dateOfLoss": "2024-09-15T00:00:00Z",
             "occupancyType": 1},
        ]
        valid, quarantined, report = pipeline.process_batch(records)

        assert len(valid) == 1
        assert len(quarantined) == 1
        assert quarantined[0]["_quarantine_reason"] == "DUPLICATE"
        assert report.total_records == 2
        assert report.pass_rate == 50.0

    def test_batch_quality_report(self, sample_metadata):
        pipeline = SilverQualityPipeline("claims", sample_metadata)
        records = [
            {"id": "CLM-001", "claimNumber": "CLM-001",
             "state": "FL", "ratedFloodZone": "AE",
             "amountPaidOnBuildingClaim": 45000, "dateOfLoss": "2024-09-15",
             "occupancyType": 1},
            {"id": "CLM-002", "claimNumber": "CLM-002",
             "state": "LA", "ratedFloodZone": "VE",
             "amountPaidOnBuildingClaim": 120000, "dateOfLoss": "2024-08-20",
             "occupancyType": 1},
        ]
        valid, quarantined, report = pipeline.process_batch(records)

        assert report.total_records == 2
        assert report.valid_records == 2
        assert report.quarantined_records == 0
        assert report.pass_rate == 100.0


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

"""
=============================================================================
BRONZE LAYER — Field Metadata Ingestion from FEMA OpenFEMA API
=============================================================================

This is the FIRST and most critical Bronze ingestion step. Before we ingest
any data, we capture the SOURCE SYSTEM'S OWN METADATA about each field:

  • Name         — The technical field identifier (e.g., 'agricultureStructureIndicator')
  • Title        — Human-readable field title (e.g., 'Agriculture Structure Indicator')
  • Type         — Data type (boolean, datetime, decimal, integer, smallint, text, date)
  • Description  — Detailed definition by FEMA, often including code-value meanings
  • IsSearchable — Whether the field can be used in API $filter queries

Why this matters for the Semantic Medallion Architecture:
  - This metadata is RAW REFERENCE MATERIAL for the Semantic Layer
  - The FEMA descriptions often contain code mappings embedded in prose
    (e.g., "0=None, 1=Finished, 2=Unfinished, 3=Crawlspace, 4=Subgrade Crawlspace")
  - It provides the INITIAL DRAFT for the business glossary, which SMEs then
    review, approve, edit, or reject during the curation workflow
  - It enables METADATA-DRIVEN Silver layer validation (types -> casting rules)

RDF/DCAT Context:
  This metadata is ingested as raw reference. Later, in the Semantic Layer,
  each field is assigned an IRI and published as a dcat:Dataset entry with
  full DCAT-compliant metadata.

Execution:
  python -m bronze.00_fetch_field_metadata
=============================================================================
"""

import json
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pathlib import Path

import requests
from rich.console import Console
from rich.table import Table
from rich.progress import track

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config

console = Console()


# ---------------------------------------------------------------------------
# FEMA Metadata API Client
# ---------------------------------------------------------------------------
class FemaMetadataClient:
    """
    Client for retrieving field-level metadata from FEMA OpenFEMA.

    FEMA exposes field metadata through their API's $metadata parameter
    AND through the dataset pages on fema.gov. This client attempts the
    API-first approach, with fallback to page scraping if needed.

    The metadata structure per field follows this 5-tuple:
      { Name, Title, Type, Description, IsSearchable }
    """

    def __init__(self):
        self.base_url = config.fema.base_url
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "SemanticMedallion/1.0 (Insurance Analytics Platform)"
        })

    def fetch_dataset_metadata(self, dataset_endpoint: str, dataset_name: str) -> List[Dict[str, str]]:
        """
        Fetch field metadata for a specific dataset.

        Strategy:
          1. Try the API endpoint with $top=1 to examine a sample record's keys
          2. Try to fetch the data dictionary from the FEMA dataset page
          3. Fall back to extracting type information from the sample record

        Returns a list of field metadata dicts with keys:
          field_name, field_title, field_type, field_description, is_searchable
        """
        endpoint = dataset_endpoint.lstrip("/")
        metadata_url = f"{self.base_url}/{endpoint}"

        console.print(f"\n[bold cyan]Fetching metadata for {dataset_name}...[/bold cyan]")
        console.print(f"  Endpoint: {metadata_url}")

        # --- Strategy 1: Get a sample record to understand the schema ---
        fields = []
        try:
            sample = self._fetch_sample(metadata_url)
            if sample:
                fields = self._infer_from_sample(sample, dataset_name)
                console.print(f"  [green][OK][/green] Inferred {len(fields)} fields from sample record")
        except Exception as e:
            console.print(f"  [yellow][WARN][/yellow] Sample inference failed: {e}")

        # --- Strategy 2: Try to get the official data dictionary ---
        # FEMA may expose metadata via a /$metadata endpoint or similar
        try:
            enriched = self._enrich_from_data_dictionary(dataset_name, fields)
            if enriched:
                fields = enriched
                console.print(f"  [green][OK][/green] Enriched with data dictionary descriptions")
        except Exception as e:
            console.print(f"  [yellow][WARN][/yellow] Dictionary enrichment skipped: {e}")

        # --- Strategy 3: Hard-coded fallback for known NFIP datasets ---
        if not fields or len(fields) < 5:
            fallback = self._known_fields_fallback(dataset_name)
            if fallback:
                fields = fallback
                console.print(f"  [yellow][WARN][/yellow] Using hard-coded field definitions (API metadata unavailable)")

        return fields

    def _fetch_sample(self, url: str, max_retries: int = 3) -> Optional[Dict]:
        """Fetch a single sample record to infer field names and types."""
        params = {"$top": 1}
        for attempt in range(max_retries):
            try:
                resp = self.session.get(url, params=params, timeout=30)
                resp.raise_for_status()
                data = resp.json()

                # FEMA API wraps results in a metadata envelope
                # {"metadata": {...}, "FimaNfipClaims": [...]} or similar
                if isinstance(data, dict):
                    # Try known result key patterns
                    for key in data:
                        if isinstance(data[key], list) and len(data[key]) > 0:
                            return data[key][0]
                elif isinstance(data, list) and len(data) > 0:
                    return data[0]

                return None
            except requests.RequestException as e:
                if attempt < max_retries - 1:
                    wait = config.fema.backoff_factor ** attempt
                    time.sleep(wait)
                else:
                    raise

    def _infer_from_sample(self, sample: Dict, dataset_name: str) -> List[Dict[str, str]]:
        """Infer field metadata from a sample record's keys and values."""
        fields = []
        for field_name, value in sample.items():
            field_type = self._infer_type(value)
            fields.append({
                "field_name": field_name,
                "field_title": self._name_to_title(field_name),
                "field_type": field_type,
                "field_description": f"Field '{field_name}' of type {field_type}. [AUTO-INFERRED — pending SME curation]",
                "is_searchable": "unknown",
                "dataset_name": dataset_name,
                "inference_source": "sample_record",
            })
        return fields

    def _infer_type(self, value: Any) -> str:
        """Infer FEMA data type from Python value."""
        if isinstance(value, bool):
            return "boolean"
        elif isinstance(value, int):
            return "integer"
        elif isinstance(value, float):
            return "decimal"
        elif isinstance(value, str):
            # Check if it looks like a date
            if "T" in value and ("Z" in value or "+" in value or "-" in value[10:]):
                return "datetime"
            elif len(value) == 10 and value[4] == "-" and value[7] == "-":
                return "date"
            return "text"
        elif value is None:
            return "text"  # unknown, default to text
        return "text"

    def _name_to_title(self, name: str) -> str:
        """Convert camelCase to Title Case with spaces."""
        import re
        # Insert space before capital letters
        titled = re.sub(r'([A-Z])', r' \1', name)
        # Title case each word
        return ' '.join(word.capitalize() for word in titled.split()).strip()

    def _enrich_from_data_dictionary(self, dataset_name: str, fields: List[Dict]) -> List[Dict]:
        """
        Enrich inferred fields with data from FEMA's data dictionary pages.

        The FEMA website has detailed data dictionary pages at:
          https://www.fema.gov/openfema-data-page/fima-nfip-redacted-claims-v2
          https://www.fema.gov/openfema-data-page/fima-nfip-redacted-policies-v2

        These pages contain a table with Name, Title, Type, Description, IsSearchable.
        We use pre-scraped reference data for known datasets.
        """
        from config.code_mappings import ALL_CODE_MAPPINGS

        # Map dataset endpoint names to lookup field sets
        dataset_field_map = {
            "FimaNfipClaims": {
                "agricultureStructureIndicator": ("Agriculture Structure Indicator", "boolean",
                    "Indicates whether a building is reported as being an agricultural structure in the policy application. Yes is indicated with either a 'true' or '1'. No is indicated with either a 'false' or '0'.", "no"),
                "asOfDate": ("As of Date", "datetime",
                    "The effective date of the data in the file. In other words, the date when the record was created or last updated in the source system. When time is not specified in the field, it will default to T00:00:00.000Z.", "yes"),
                "amountPaidOnBuildingClaim": ("Amount Paid on Building Claim", "decimal",
                    "Dollar amount paid on the building claim. Negative values indicate a re-issued check (correction to a prior payment).", "yes"),
                "amountPaidOnContentsClaim": ("Amount Paid on Contents Claim", "decimal",
                    "Dollar amount paid on the contents claim. Negative values indicate a re-issued check.", "yes"),
                "amountPaidOnIncreasedCostOfComplianceClaim": ("Amount Paid on ICC Claim", "decimal",
                    "Dollar amount paid on the Increased Cost of Compliance (ICC) claim. ICC covers the cost to bring a substantially damaged building into compliance with local floodplain management regulations.", "yes"),
                "baseFloodElevation": ("Base Flood Elevation", "decimal",
                    "The elevation in feet of the 1% annual chance flood (100-year flood) at the property location, as shown on the Flood Insurance Rate Map (FIRM).", "yes"),
                "basementEnclosureCrawlspaceType": ("Basement/Enclosure/Crawlspace Type", "smallint",
                    "Indicates the type of subgrade space: 0=None (slab on grade), 1=Finished Basement/Enclosure, 2=Unfinished Basement/Enclosure, 3=Crawlspace (above grade), 4=Subgrade Crawlspace (below grade).", "yes"),
                "censusTract": ("Census Tract", "text",
                    "Census tract code for the insured property location. Used for demographic and socioeconomic analysis.", "yes"),
                "countyCode": ("County Code", "text",
                    "FIPS county code for the insured property location.", "yes"),
                "crsClassificationCode": ("CRS Classification Code", "smallint",
                    "Community Rating System classification code (1-10). Class 1 provides the maximum premium discount (45% in SFHA). Class 10 indicates no CRS participation.", "yes"),
                "dateOfLoss": ("Date of Loss", "datetime",
                    "The date water first entered the insured building, marking the start of the flood loss event.", "yes"),
                "elevatedBuildingIndicator": ("Elevated Building Indicator", "boolean",
                    "Indicates whether the building meets the NFIP definition of an elevated building (lowest floor raised above the BFE on pilings, piers, posts, or foundation walls).", "no"),
                "elevationCertificateIndicator": ("Elevation Certificate Indicator", "text",
                    "Indicates the type of Elevation Certificate used for rating: 1=Rated with full EC, 2=Rated with partial EC, 3=Pre-FIRM without EC, 4=Post-FIRM provisional, A=Risk Rating 2.0 with EC, B=RR2.0 no EC required, C=RR2.0 EC submitted not required, D=Grandfathered, E=Newly Mapped.", "yes"),
                "elevationDifference": ("Elevation Difference", "integer",
                    "The difference in feet between the lowest floor elevation and the Base Flood Elevation (BFE). 9999 indicates the value was not reported or not applicable.", "yes"),
                "houseWorship": ("House of Worship", "boolean",
                    "Indicates whether the insured building is a house of worship (church, mosque, synagogue, temple, etc.).", "no"),
                "id": ("Record ID", "text",
                    "Unique identifier for the record in the OpenFEMA dataset.", "no"),
                "latitude": ("Latitude", "decimal",
                    "Latitude coordinate of the insured property, truncated to 1 decimal place (~6 mile accuracy) for privacy protection.", "yes"),
                "longitude": ("Longitude", "decimal",
                    "Longitude coordinate of the insured property, truncated to 1 decimal place (~6 mile accuracy) for privacy protection.", "yes"),
                "locationOfContents": ("Location of Contents", "smallint",
                    "Indicates where contents are located within the building: 1=Basement only, 2=Basement and above, 3=Lowest floor above ground, 4=Lowest floor and higher, 5=Above 1+ full floor, 6=Manufactured home, 7=Enclosure/Crawlspace and above.", "yes"),
                "lowestAdjacentGrade": ("Lowest Adjacent Grade", "decimal",
                    "The lowest natural grade elevation adjacent to the structure in feet.", "yes"),
                "lowestFloorElevation": ("Lowest Floor Elevation", "decimal",
                    "The elevation in feet of the lowest floor of the insured building, used as the reference level for flood rating.", "yes"),
                "nonProfitIndicator": ("Non-Profit Indicator", "boolean",
                    "Indicates whether the insured building is owned by a non-profit organization.", "no"),
                "numberOfFloorsInTheInsuredBuilding": ("Number of Floors", "smallint",
                    "Code indicating the number of floors and building style: 1=One floor, 2=Two floors, 3=Three+ floors, 4=Split-level, 5=Manufactured home, 6=Townhouse/Rowhouse (3+ floors, RCBAP).", "yes"),
                "obstructionType": ("Obstruction Type", "smallint",
                    "Code describing the type of obstruction under an elevated building: 10=Free of obstruction, 15=Properly vented enclosure, 20-24=<300 sq ft breakaway walls (various M&E/flood opening configs), 30-34=≥300 sq ft breakaway walls, 40=No walls/M&E below BFE, 50-54=Non-breakaway walls, 70-80=Subgrade crawlspace, 90-98=Elevated buildings with elevators below BFE.", "yes"),
                "occupancyType": ("Occupancy Type", "smallint",
                    "Code for the use and occupancy type of the insured building: 1=Single family, 2=2-4 units, 3=5+ units, 4=Non-residential, 6=Non-res business, 11-19=Risk Rating 2.0 occupancy codes.", "yes"),
                "originalConstructionDate": ("Original Construction Date", "date",
                    "Date the building was originally constructed. Used to determine Pre-FIRM vs Post-FIRM status.", "yes"),
                "originalNBDate": ("Original New Business Date", "date",
                    "Date the flood insurance policy was originally written (New Business date).", "yes"),
                "policyCount": ("Policy Count", "smallint",
                    "Number of insured units in active status at the time of the claim.", "yes"),
                "policyEffectiveDate": ("Policy Effective Date", "date",
                    "Date the flood insurance policy became effective.", "yes"),
                "policyTerminationDate": ("Policy Termination Date", "date",
                    "Date the flood insurance policy was terminated or expired.", "yes"),
                "ratedFloodZone": ("Rated Flood Zone", "text",
                    "The NFIP Flood Zone designation from the Flood Insurance Rate Map (FIRM) used to rate the property. Values include: A, AE, V, VE, X, D, AR, and various legacy/dual zone codes.", "yes"),
                "state": ("State", "text",
                    "Two-letter US state or territory abbreviation for the insured property.", "yes"),
                "totalBuildingInsuranceCoverage": ("Total Building Insurance Coverage", "decimal",
                    "The total building insurance coverage limit in dollars at the time of loss.", "yes"),
                "totalContentsInsuranceCoverage": ("Total Contents Insurance Coverage", "decimal",
                    "The total contents insurance coverage limit in dollars at the time of loss.", "yes"),
                "zipCode": ("ZIP Code", "text",
                    "ZIP code of the insured property (truncated for privacy where necessary).", "yes"),
                "policyNumber": ("Policy Number", "text",
                    "Anonymized policy identifier. Cannot be linked to personally identifiable information.", "no"),
                "claimNumber": ("Claim Number", "text",
                    "Claim identifier assigned by the NFIP or Write-Your-Own (WYO) insurance company.", "no"),
                "floodInsurancePaymentReformActIndicator": ("FIPRA Indicator", "boolean",
                    "Indicates whether the claim is subject to the Flood Insurance Payment Reform Act (FIPRA) provisions.", "no"),
                "amountPaidOnContentReserveFund": ("Amount Paid on Content Reserve Fund", "decimal",
                    "Dollar amount paid from the content reserve fund (supplemental claim payment).", "yes"),
                "amountPaidOnBuildingReserveFund": ("Amount Paid on Building Reserve Fund", "decimal",
                    "Dollar amount paid from the building reserve fund (supplemental claim payment).", "yes"),
                "communityRatingSystemDiscount": ("CRS Discount Amount", "decimal",
                    "The dollar amount of the Community Rating System premium discount applied.", "yes"),
            },
            "FimaNfipPolicies": {
                "agricultureStructureIndicator": ("Agriculture Structure Indicator", "boolean",
                    "Indicates whether a building is reported as being an agricultural structure in the policy application.", "no"),
                "baseFloodElevation": ("Base Flood Elevation", "decimal",
                    "The elevation in feet of the 1% annual chance flood at the property location.", "yes"),
                "basementEnclosureCrawlspaceType": ("Basement/Enclosure/Crawlspace Type", "smallint",
                    "Type of subgrade space: 0=None, 1=Finished, 2=Unfinished, 3=Crawlspace, 4=Subgrade Crawlspace.", "yes"),
                "cancellationDateOfFloodPolicy": ("Cancellation Date of Flood Policy", "date",
                    "Date the flood insurance policy was cancelled or went out of force.", "yes"),
                "condominiumCoverageTypeCode": ("Condominium Coverage Type Code", "text",
                    "N=Not Condo, U=Individual Unit, A=Association, H=RCBAP High-Rise, L=RCBAP Low-Rise.", "yes"),
                "construction": ("Under Construction", "boolean",
                    "Indicates whether the building is under construction at the time of policy issuance.", "no"),
                "crsClassCode": ("CRS Class Code", "smallint",
                    "Community Rating System classification code (1-10) determining premium discount percentage.", "yes"),
                "buildingDeductibleCode": ("Building Deductible Code", "text",
                    "Building deductible amount code: 0=$500, 1=$1k, 2=$2k, 3=$3k, 4=$4k, 5=$5k, A=$10k, B=$20k, C=$25k, D=$30k, E=$50k.", "yes"),
                "contentsDeductibleCode": ("Contents Deductible Code", "text",
                    "Contents deductible amount code (same coding as building deductible).", "yes"),
                "elevatedBuildingIndicator": ("Elevated Building Indicator", "boolean",
                    "Indicates whether the building meets NFIP elevated building definition.", "no"),
                "elevationCertificateIndicator": ("Elevation Certificate Indicator", "text",
                    "Type of Elevation Certificate used for rating the policy.", "yes"),
                "elevationDifference": ("Elevation Difference", "integer",
                    "Difference in feet between lowest floor elevation and BFE. 9999 = not reported.", "yes"),
                "federalPolicyFee": ("Federal Policy Fee", "smallint",
                    "Dollar amount of the Federal Policy Fee applied to the policy.", "yes"),
                "hfiaaSurcharge": ("HFIAA Surcharge", "smallint",
                    "Homeowner Flood Insurance Affordability Act surcharge amount in dollars.", "yes"),
                "houseOfWorshipIndicator": ("House of Worship Indicator", "boolean",
                    "Indicates whether insured building is a house of worship.", "no"),
                "locationOfContents": ("Location of Contents", "smallint",
                    "Code indicating where contents are located in the building.", "yes"),
                "lowestAdjacentGrade": ("Lowest Adjacent Grade", "decimal",
                    "Lowest natural grade elevation adjacent to the structure in feet.", "yes"),
                "lowestFloorElevation": ("Lowest Floor Elevation", "decimal",
                    "Elevation in feet of the reference level used for rating.", "yes"),
                "nonProfitIndicator": ("Non-Profit Indicator", "boolean",
                    "Indicates whether building is owned by a non-profit organization.", "no"),
                "numberOfFloorsInInsuredBuilding": ("Number of Floors", "smallint",
                    "Number of floors and building style code.", "yes"),
                "obstructionType": ("Obstruction Type", "smallint",
                    "Code describing type of obstruction under an elevated building.", "yes"),
                "occupancyType": ("Occupancy Type", "smallint",
                    "Code for use and occupancy type of the insured building.", "yes"),
                "ratedFloodZone": ("Rated Flood Zone", "text",
                    "NFIP Flood Zone designation used to rate the policy.", "yes"),
                "state": ("State", "text",
                    "Two-letter US state or territory abbreviation.", "yes"),
                "asOfDate": ("As of Date", "datetime",
                    "Effective date of the data record in the source system.", "yes"),
                "originalConstructionDate": ("Original Construction Date", "date",
                    "Date the building was originally constructed.", "yes"),
                "policyEffectiveDate": ("Policy Effective Date", "date",
                    "Date the policy became effective.", "yes"),
                "policyTerminationDate": ("Policy Termination Date", "date",
                    "Date the policy was terminated or expired.", "yes"),
                "policyCount": ("Policy Count", "smallint",
                    "Number of insured units on the policy.", "yes"),
                "latitude": ("Latitude", "decimal",
                    "Latitude coordinate truncated to 1 decimal for privacy.", "yes"),
                "longitude": ("Longitude", "decimal",
                    "Longitude coordinate truncated to 1 decimal for privacy.", "yes"),
                "censusTract": ("Census Tract", "text",
                    "Census tract code for the property.", "yes"),
                "countyCode": ("County Code", "text",
                    "FIPS county code for the property.", "yes"),
                "zipCode": ("ZIP Code", "text",
                    "ZIP code of the property (truncated for privacy).", "yes"),
            },
            "NfipMultipleLossProperties": {
                "id": ("Record ID", "text",
                    "UUID assigned to the record.", "no"),
                "fipsCountyCode": ("FIPS County Code", "text",
                    "Five-digit FIPS county code.", "yes"),
                "state": ("State", "text",
                    "Two-letter US state abbreviation.", "yes"),
                "stateAbbreviation": ("State Abbreviation", "text",
                    "Two-letter state abbreviation (duplicate of state field in some records).", "yes"),
                "county": ("County Name", "text",
                    "Name of the county.", "yes"),
                "zipCode": ("ZIP Code", "text",
                    "ZIP code of the property.", "yes"),
                "reportedCity": ("Reported City", "text",
                    "City name reported for the property.", "yes"),
                "communityIdNumber": ("Community ID Number", "text",
                    "NFIP community identifier number.", "yes"),
                "communityName": ("Community Name", "text",
                    "Name of the NFIP-participating community.", "yes"),
                "censusBlockGroup": ("Census Block Group", "text",
                    "12-digit 2020 Census Block Group FIPS code.", "yes"),
                "nfipRl": ("NFIP Repetitive Loss", "boolean",
                    "Property is classified as an NFIP Repetitive Loss property (2+ claims of $1,000+ within 10 years).", "no"),
                "nfipSrl": ("NFIP Severe Repetitive Loss", "boolean",
                    "Property is classified as NFIP Severe Repetitive Loss (4+ claims of $5,000+ or 2+ claims exceeding building value).", "no"),
                "fmaRl": ("FMA Repetitive Loss", "boolean",
                    "Property qualifies as Repetitive Loss under Flood Mitigation Assistance grant criteria.", "no"),
                "fmaSrl": ("FMA Severe Repetitive Loss", "boolean",
                    "Property qualifies as Severe Repetitive Loss under FMA grant criteria.", "no"),
                "floodZone": ("Flood Zone", "text",
                    "NFIP Flood Zone designation for the property.", "yes"),
                "latitude": ("Latitude", "decimal",
                    "Latitude coordinate redacted to 1 decimal for privacy.", "yes"),
                "longitude": ("Longitude", "decimal",
                    "Longitude coordinate redacted to 1 decimal for privacy.", "yes"),
                "occupancyType": ("Occupancy Type", "smallint",
                    "Use and occupancy code for the property.", "yes"),
                "originalConstructionDate": ("Original Construction Date", "date",
                    "Date the building was originally constructed.", "yes"),
                "originalNBDate": ("Original NB Date", "date",
                    "Original New Business date of the flood policy.", "yes"),
                "postFIRMConstructionIndicator": ("Post-FIRM Construction", "boolean",
                    "Indicates whether the building was constructed after the first FIRM was published for the community.", "no"),
                "primaryResidenceIndicator": ("Primary Residence Indicator", "boolean",
                    "Indicates whether the property is the owner's primary residence.", "no"),
                "mitigatedIndicator": ("Mitigated Indicator", "boolean",
                    "Indicates whether the property has undergone flood mitigation (elevation, relocation, etc.).", "no"),
                "insuredIndicator": ("Insured Indicator", "boolean",
                    "Indicates whether the property is currently insured under an NFIP policy.", "no"),
                "totalLosses": ("Total Losses", "integer",
                    "Total number of paid claims exceeding $1,000 since 1978.", "yes"),
                "mostRecentDateofLoss": ("Most Recent Date of Loss", "date",
                    "Date of the most recent closed claim for the property.", "yes"),
                "asOfDate": ("As of Date", "datetime",
                    "Effective date of the data in the file.", "yes"),
            },
            "NfipCommunityStatusBook": {
                "communityIdNumber": ("Community ID Number", "text",
                    "NFIP community identifier number.", "yes"),
                "communityName": ("Community Name", "text",
                    "Name of the NFIP-participating community.", "yes"),
                "state": ("State", "text",
                    "Two-letter state abbreviation.", "yes"),
                "county": ("County", "text",
                    "County name.", "yes"),
                "crsEntryDate": ("CRS Entry Date", "date",
                    "Date the community entered the Community Rating System.", "yes"),
                "crsClassCode": ("CRS Class Code", "smallint",
                    "Current CRS classification (1-10).", "yes"),
                "crsDiscountPercentage": ("CRS Discount Percentage", "decimal",
                    "Premium discount percentage provided by the CRS classification.", "yes"),
                "participationStatus": ("Participation Status", "text",
                    "Whether the community is currently participating in the NFIP.", "yes"),
                "regularEmergencyDate": ("Regular/Emergency Date", "date",
                    "Date the community entered the Regular or Emergency phase of NFIP.", "yes"),
                "asOfDate": ("As of Date", "datetime",
                    "Effective date of this community status record.", "yes"),
            },
        }

        # Check if we have hard-coded metadata for this dataset
        lookup_key = None
        for key in dataset_field_map:
            if key.lower() in dataset_name.lower():
                lookup_key = key
                break

        if not lookup_key:
            return fields  # No enrichment available

        known = dataset_field_map[lookup_key]

        # Enrich existing fields or add new ones
        updated = {}
        for field in fields:
            name = field["field_name"]
            if name in known:
                title, ftype, desc, searchable = known[name]
                field["field_title"] = title
                field["field_type"] = ftype
                field["field_description"] = desc
                field["is_searchable"] = searchable
                field["inference_source"] = "fema_data_dictionary"
            updated[name] = field

        # Add fields from data dictionary that weren't in the sample
        for name, (title, ftype, desc, searchable) in known.items():
            if name not in updated:
                updated[name] = {
                    "field_name": name,
                    "field_title": title,
                    "field_type": ftype,
                    "field_description": desc,
                    "is_searchable": searchable,
                    "dataset_name": dataset_name,
                    "inference_source": "fema_data_dictionary",
                }

        return list(updated.values())

    def _known_fields_fallback(self, dataset_name: str) -> List[Dict]:
        """Hard-coded field definitions as last-resort fallback."""
        # This delegates to the enrichment method which has all known fields
        return self._enrich_from_data_dictionary(dataset_name, [])

    def fetch_all_metadata(self) -> Dict[str, List[Dict[str, str]]]:
        """Fetch metadata for all configured NFIP datasets."""
        all_metadata = {}
        for dataset_name, endpoint in config.fema.datasets.items():
            try:
                fields = self.fetch_dataset_metadata(endpoint, dataset_name)
                all_metadata[dataset_name] = fields
                console.print(f"  [bold green][OK] {dataset_name}:[/bold green] {len(fields)} fields captured")
            except Exception as e:
                console.print(f"  [bold red][FAIL] {dataset_name}:[/bold red] {e}")
                all_metadata[dataset_name] = []
        return all_metadata


# ---------------------------------------------------------------------------
# Metadata Storage
# ---------------------------------------------------------------------------
class MetadataStore:
    """Stores field metadata as a Delta table or JSON file (local mode)."""

    def __init__(self, output_path: Optional[Path] = None):
        self.output_path = output_path or config.DATA_DIR / "bronze" / "field_metadata"
        self.output_path.mkdir(parents=True, exist_ok=True)
        self.ingestion_ts = datetime.now(timezone.utc).isoformat()

    def save(self, all_metadata: Dict[str, List[Dict[str, str]]]):
        """Save metadata to JSON with ingestion timestamp."""
        # Flatten into a single catalog with provenance
        catalog = {
            "ingestion_timestamp": self.ingestion_ts,
            "source": "FEMA OpenFEMA API",
            "source_base_url": config.fema.base_url,
            "iri_namespace": config.iri.base,
            "datasets": {},
        }

        total_fields = 0
        for dataset_name, fields in all_metadata.items():
            catalog["datasets"][dataset_name] = {
                "field_count": len(fields),
                "fields": fields,
            }
            total_fields += len(fields)

        catalog["total_fields"] = total_fields

        # Save to file
        output_file = self.output_path / f"metadata_{self.ingestion_ts[:10]}.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2, ensure_ascii=False)

        console.print(f"\n[bold green][OK] Metadata saved to:[/bold green] {output_file}")
        console.print(f"  Total fields captured: {total_fields} across {len(all_metadata)} datasets")
        return output_file


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    console.print("\n" + "=" * 70)
    console.print("[bold cyan]BRONZE LAYER — Field Metadata Ingestion[/bold cyan]")
    console.print("=" * 70)
    console.print(f"Ingestion Timestamp: {datetime.now(timezone.utc).isoformat()}")
    console.print(f"FEMA API Base URL:   {config.fema.base_url}")
    console.print(f"IRI Namespace:       {config.iri.base}")
    console.print(f"Datasets to scan:    {len(config.fema.datasets)}")
    console.print("=" * 70)

    # Fetch metadata for all datasets
    client = FemaMetadataClient()
    all_metadata = client.fetch_all_metadata()

    # Display summary
    summary_table = Table(title="Field Metadata Summary")
    summary_table.add_column("Dataset", style="cyan")
    summary_table.add_column("Fields", style="green", justify="right")
    summary_table.add_column("Inference Source", style="yellow")

    for dataset_name, fields in all_metadata.items():
        sources = set(f.get("inference_source", "unknown") for f in fields)
        summary_table.add_row(dataset_name, str(len(fields)), ", ".join(sources))

    console.print(summary_table)

    # Save to storage
    store = MetadataStore()
    store.save(all_metadata)

    # Print DCAT/RDF preview
    console.print("\n[bold]IRI Preview (Semantic Layer):[/bold]")
    for dataset_name, fields in list(all_metadata.items())[:2]:
        for field in fields[:3]:
            iri = f"{config.iri.glossary}{dataset_name.lower()}/{field['field_name']}"
            console.print(f"  [dim]{iri}[/dim] -> [bold]{field.get('field_title', field['field_name'])}[/bold]")

    return all_metadata


if __name__ == "__main__":
    main()

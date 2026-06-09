"""
=============================================================================
Semantic Medallion Architecture — Domain Code Mappings
=============================================================================

This module provides comprehensive code-to-business-description mappings for
all NFIP coded fields. These are INGESTED AS REFERENCE DATA for the Semantic
Layer's SME Curation process — they are NOT automatically applied to Silver.

In the Semantic Medallion Architecture, business meaning is AUTHORED by
domain experts. These mappings serve as the initial DRAFT that SMEs review,
approve, edit, or reject during the curation workflow.

Each mapping follows the SKOS (Simple Knowledge Organization System) W3C
standard, where:
  - Codes are skos:Concept entities
  - Labels are skos:prefLabel
  - Descriptions are skos:definition
  - Hierarchies are skos:broader / skos:narrower

Source of Truth: NFIP Flood Insurance Manual (October 2025 edition),
FEMA OpenFEMA data dictionaries, FEMA CRS Guide.
=============================================================================
"""

# ===========================================================================
# FLOOD ZONE CODES
# Source: NFIP Flood Insurance Manual, Section 3 — Flood Zones
# ===========================================================================
FLOOD_ZONE_MAPPING = {
    # HIGH-RISK COASTAL ZONES (V zones — Velocity hazard)
    "V": {
        "label": "Coastal High Hazard — Velocity Zone",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Coastal areas with velocity hazard (wave action). Base Flood Elevation determined.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "VE": {
        "label": "Coastal High Hazard — Velocity Zone (Elevation Determined)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Coastal areas subject to wave action. BFE is determined and shown on FIRM.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "V1": {
        "label": "Coastal High Hazard — Velocity Zone (V1-V30)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy designation for coastal velocity zones. Now mapped to VE on modern FIRMs.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "V2": {
        "label": "Coastal High Hazard — Velocity Zone (V2)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy coastal velocity zone designation.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "V30": {
        "label": "Coastal High Hazard — Velocity Zone (V30)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy coastal velocity zone designation.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "VE/V1-V30": {
        "label": "Coastal High Hazard — Velocity Zone (VE or Legacy V1-V30)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Properties that may be rated as VE or legacy V1-V30 zone.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },

    # HIGH-RISK RIVERINE/INLAND ZONES (A zones)
    "A": {
        "label": "High-Risk Flood Zone — No BFE Determined",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Areas subject to inundation by the 1% annual chance flood. No Base Flood Elevation determined.",
        "elevation_certificate_required": False,
        "mandatory_purchase": True,
    },
    "AE": {
        "label": "High-Risk Flood Zone — BFE Determined",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Areas subject to inundation by the 1% annual chance flood. BFE is determined and shown on FIRM.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "A1": {
        "label": "High-Risk Flood Zone (A1-A30 — Legacy)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy designation. Now mapped to AE on modern FIRMs.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "A30": {
        "label": "High-Risk Flood Zone (A30 — Legacy)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy designation. Now mapped to AE on modern FIRMs.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AE/A1-A30": {
        "label": "High-Risk Flood Zone (AE or Legacy A1-A30)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Properties that may be rated as AE or legacy A1-A30 zone.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AH": {
        "label": "High-Risk Shallow Flooding Zone — Ponding",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Areas subject to shallow flooding (1-3 feet) with ponding. BFE determined.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AHB": {
        "label": "High-Risk Shallow Flooding Zone — Ponding (Legacy AHB)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy designation for shallow flooding with ponding.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AO": {
        "label": "High-Risk Shallow Flooding Zone — Sheet Flow",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Areas subject to shallow flooding (1-3 feet) with sheet flow. Average depth determined.",
        "elevation_certificate_required": False,
        "mandatory_purchase": True,
    },
    "AOB": {
        "label": "High-Risk Shallow Flooding Zone — Sheet Flow (Legacy AOB)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain)",
        "characteristics": "Legacy designation for shallow flooding with sheet flow.",
        "elevation_certificate_required": False,
        "mandatory_purchase": True,
    },
    "A99": {
        "label": "High-Risk Flood Zone — Protected by Flood Control System",
        "risk_level": "Moderate-High",
        "annual_flood_chance": "1% (100-year floodplain with protection)",
        "characteristics": "Areas protected by a federal flood control system under construction or rehabilitation.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AR": {
        "label": "High-Risk Flood Zone — Temporarily Increased Risk (Restoration)",
        "risk_level": "High",
        "annual_flood_chance": "1% (100-year floodplain during restoration)",
        "characteristics": "Areas where flood control system is being restored. Temporarily increased risk.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AR/AE": {
        "label": "High-Risk Dual Zone — AR with AE base floodplain",
        "risk_level": "High",
        "annual_flood_chance": "1% (dual zone)",
        "characteristics": "Dual zone: AR flood control restoration area with underlying AE floodplain.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AR/AH": {
        "label": "High-Risk Dual Zone — AR with AH base floodplain",
        "risk_level": "High",
        "annual_flood_chance": "1% (dual zone)",
        "characteristics": "Dual zone: AR flood control restoration area with underlying AH floodplain.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AR/AO": {
        "label": "High-Risk Dual Zone — AR with AO base floodplain",
        "risk_level": "High",
        "annual_flood_chance": "1% (dual zone)",
        "characteristics": "Dual zone: AR flood control restoration area with underlying AO floodplain.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },
    "AR/A": {
        "label": "High-Risk Dual Zone — AR with A base floodplain",
        "risk_level": "High",
        "annual_flood_chance": "1% (dual zone)",
        "characteristics": "Dual zone: AR flood control restoration area with underlying A floodplain.",
        "elevation_certificate_required": True,
        "mandatory_purchase": True,
    },

    # MODERATE-TO-LOW RISK ZONES
    "X": {
        "label": "Moderate-to-Low Risk Zone",
        "risk_level": "Low-Moderate",
        "annual_flood_chance": "0.2% (500-year floodplain) or protected by levee",
        "characteristics": "Areas outside the 1% annual chance floodplain. Includes areas of 0.2% annual chance flood and areas protected by accredited levee systems.",
        "elevation_certificate_required": False,
        "mandatory_purchase": False,
    },
    "B": {
        "label": "Moderate Risk Zone (B — Legacy)",
        "risk_level": "Moderate",
        "annual_flood_chance": "0.2% (500-year floodplain)",
        "characteristics": "Legacy designation for moderate-risk areas. Now mapped to shaded X on modern FIRMs.",
        "elevation_certificate_required": False,
        "mandatory_purchase": False,
    },
    "C": {
        "label": "Low Risk Zone (C — Legacy)",
        "risk_level": "Low",
        "annual_flood_chance": "< 0.2% (minimal flood hazard)",
        "characteristics": "Legacy designation for low-risk areas. Now mapped to unshaded X on modern FIRMs.",
        "elevation_certificate_required": False,
        "mandatory_purchase": False,
    },
    "X/B": {
        "label": "Moderate Risk Zone (Shaded X — Legacy B)",
        "risk_level": "Moderate",
        "annual_flood_chance": "0.2% (500-year floodplain)",
        "characteristics": "Moderate-risk area. Shaded X zone on FIRM. Legacy B designation.",
        "elevation_certificate_required": False,
        "mandatory_purchase": False,
    },
    "X/C": {
        "label": "Low Risk Zone (Unshaded X — Legacy C)",
        "risk_level": "Low",
        "annual_flood_chance": "< 0.2% (minimal flood hazard)",
        "characteristics": "Low-risk area. Unshaded X zone on FIRM. Legacy C designation.",
        "elevation_certificate_required": False,
        "mandatory_purchase": False,
    },

    # UNKNOWN / UNDETERMINED
    "D": {
        "label": "Undetermined Flood Risk Zone",
        "risk_level": "Unknown",
        "annual_flood_chance": "Undetermined — flood hazard analysis not conducted",
        "characteristics": "Areas where flood hazards have not been studied. Mandatory flood insurance purchase requirements apply, but rates are not based on a determined flood zone.",
        "elevation_certificate_required": False,
        "mandatory_purchase": True,
    },
}

# ===========================================================================
# OCCUPANCY TYPE CODES
# Source: NFIP Flood Insurance Manual, Section 4 — Occupancy Types
# ===========================================================================
OCCUPANCY_TYPE_MAPPING = {
    1: {
        "label": "Single Family Home",
        "category": "Residential",
        "units": "1",
        "description": "Detached single-family residential dwelling.",
        "risk_rating_20_category": "Single Family",
        "typical_floors": "1-3",
    },
    2: {
        "label": "2-4 Unit Residential Building",
        "category": "Residential",
        "units": "2-4",
        "description": "Residential building with 2 to 4 units (duplex, triplex, quadplex).",
        "risk_rating_20_category": "Multi-Family (2-4 units)",
        "typical_floors": "1-3",
    },
    3: {
        "label": "5+ Unit Residential / Multi-Family",
        "category": "Residential",
        "units": "5+",
        "description": "Residential building with 5 or more units. Apartment buildings, condominiums.",
        "risk_rating_20_category": "Multi-Family (5+ units)",
        "typical_floors": "2+",
    },
    4: {
        "label": "Non-Residential Building",
        "category": "Commercial",
        "units": "N/A",
        "description": "Non-residential building: commercial, retail, office, industrial.",
        "risk_rating_20_category": "Non-Residential",
        "typical_floors": "1-5",
    },
    6: {
        "label": "Non-Residential Business (Risk Rating 2.0)",
        "category": "Commercial",
        "units": "N/A",
        "description": "Non-residential business building under Risk Rating 2.0 classification.",
        "risk_rating_20_category": "Non-Residential Business",
        "typical_floors": "1-5",
    },
    11: {
        "label": "Single Family (Risk Rating 2.0 — Pre-FIRM)",
        "category": "Residential",
        "units": "1",
        "description": "Pre-FIRM single family home rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Single Family Pre-FIRM",
    },
    12: {
        "label": "Single Family (Risk Rating 2.0 — Post-FIRM)",
        "category": "Residential",
        "units": "1",
        "description": "Post-FIRM single family home rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Single Family Post-FIRM",
    },
    13: {
        "label": "2-4 Unit (Risk Rating 2.0 — Pre-FIRM)",
        "category": "Residential",
        "units": "2-4",
        "description": "Pre-FIRM 2-4 unit building rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Multi-Family (2-4) Pre-FIRM",
    },
    14: {
        "label": "2-4 Unit (Risk Rating 2.0 — Post-FIRM)",
        "category": "Residential",
        "units": "2-4",
        "description": "Post-FIRM 2-4 unit building rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Multi-Family (2-4) Post-FIRM",
    },
    15: {
        "label": "5+ Unit (Risk Rating 2.0 — Pre-FIRM)",
        "category": "Residential",
        "units": "5+",
        "description": "Pre-FIRM multi-family building rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Multi-Family (5+) Pre-FIRM",
    },
    16: {
        "label": "5+ Unit (Risk Rating 2.0 — Post-FIRM)",
        "category": "Residential",
        "units": "5+",
        "description": "Post-FIRM multi-family building rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Multi-Family (5+) Post-FIRM",
    },
    17: {
        "label": "Non-Residential (Risk Rating 2.0 — Pre-FIRM)",
        "category": "Commercial",
        "units": "N/A",
        "description": "Pre-FIRM non-residential building rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Non-Residential Pre-FIRM",
    },
    18: {
        "label": "Non-Residential (Risk Rating 2.0 — Post-FIRM)",
        "category": "Commercial",
        "units": "N/A",
        "description": "Post-FIRM non-residential building rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Non-Residential Post-FIRM",
    },
    19: {
        "label": "Non-Residential Business (Risk Rating 2.0 — Post-FIRM)",
        "category": "Commercial",
        "units": "N/A",
        "description": "Post-FIRM non-residential business rated under Risk Rating 2.0.",
        "risk_rating_20_category": "Non-Residential Business Post-FIRM",
    },
}

# ===========================================================================
# CRS (COMMUNITY RATING SYSTEM) CLASSIFICATION
# Source: FEMA CRS Coordinator's Manual
# ===========================================================================
CRS_CLASS_MAPPING = {
    1:  {"label": "CRS Class 1 — Maximum Discount",      "sfha_discount": 45, "non_sfha_discount": 10},
    2:  {"label": "CRS Class 2",                          "sfha_discount": 40, "non_sfha_discount": 10},
    3:  {"label": "CRS Class 3",                          "sfha_discount": 35, "non_sfha_discount": 10},
    4:  {"label": "CRS Class 4",                          "sfha_discount": 30, "non_sfha_discount": 10},
    5:  {"label": "CRS Class 5",                          "sfha_discount": 25, "non_sfha_discount": 10},
    6:  {"label": "CRS Class 6",                          "sfha_discount": 20, "non_sfha_discount": 10},
    7:  {"label": "CRS Class 7",                          "sfha_discount": 15, "non_sfha_discount": 5},
    8:  {"label": "CRS Class 8",                          "sfha_discount": 10, "non_sfha_discount": 5},
    9:  {"label": "CRS Class 9 — Minimum Discount",       "sfha_discount": 5,  "non_sfha_discount": 5},
    10: {"label": "CRS Class 10 — No Discount / Non-Participating", "sfha_discount": 0, "non_sfha_discount": 0},
}

# ===========================================================================
# BASEMENT / ENCLOSURE / CRAWLSPACE TYPES
# Source: NFIP Flood Insurance Manual, Section 5
# ===========================================================================
BASEMENT_TYPE_MAPPING = {
    0: {"label": "No Basement/Enclosure/Crawlspace", "flood_vulnerability": "Low (slab on grade)"},
    1: {"label": "Finished Basement or Enclosure",   "flood_vulnerability": "Very High — finished living space below BFE"},
    2: {"label": "Unfinished Basement or Enclosure", "flood_vulnerability": "High — unfinished space below BFE"},
    3: {"label": "Crawlspace (Above-Grade)",         "flood_vulnerability": "Moderate — elevated crawlspace"},
    4: {"label": "Subgrade Crawlspace",              "flood_vulnerability": "High — below-grade crawlspace"},
}

# ===========================================================================
# CONTENTS LOCATION CODES
# Source: NFIP Flood Insurance Manual, Section 5
# ===========================================================================
CONTENTS_LOCATION_MAPPING = {
    1: "Basement only — all contents in basement/enclosure below BFE",
    2: "Basement and above — contents in basement AND on higher floors",
    3: "Lowest floor above ground — contents only on lowest elevated floor",
    4: "Lowest floor and higher — contents on lowest elevated floor AND higher floors",
    5: "Above 1+ full floor — contents located one or more full floors above the lowest elevated floor",
    6: "Manufactured/mobile home — contents located in manufactured home unit",
    7: "Enclosure/crawlspace and above — contents in enclosure/crawlspace AND on elevated floors",
}

# ===========================================================================
# NUMBER OF FLOORS CODES
# Source: NFIP Flood Insurance Manual
# ===========================================================================
FLOORS_MAPPING = {
    1: "One floor",
    2: "Two floors",
    3: "Three or more floors",
    4: "Split-level",
    5: "Manufactured/mobile home",
    6: "Townhouse/rowhouse (3+ floors, RCBAP)",
}

# ===========================================================================
# OBSTRUCTION TYPE CODES
# Source: NFIP Flood Insurance Manual, Section 5 — Elevated Buildings
# ===========================================================================
OBSTRUCTION_TYPE_MAPPING = {
    10: "Free of obstruction — no walls, enclosure, or machinery below elevated floor",
    15: "Properly vented enclosure/crawlspace with flood openings",
    20: "<300 sq ft breakaway walls, NO M&E below BFE",
    21: "<300 sq ft breakaway walls, WITH M&E below BFE",
    22: "<300 sq ft breakaway walls, NO M&E, WITH proper flood openings",
    23: "<300 sq ft breakaway walls, WITH M&E, WITH proper flood openings",
    24: "<300 sq ft breakaway walls, other configuration",
    30: "≥300 sq ft breakaway walls, NO M&E below BFE",
    31: "≥300 sq ft breakaway walls, WITH M&E below BFE",
    32: "≥300 sq ft breakaway walls, NO M&E, WITH proper flood openings",
    33: "≥300 sq ft breakaway walls, WITH M&E, WITH proper flood openings",
    34: "≥300 sq ft breakaway walls, other configuration",
    40: "No walls (open pilings/piers), M&E below BFE",
    50: "Non-breakaway walls, NO M&E below BFE",
    51: "Non-breakaway walls, WITH M&E below BFE",
    52: "Non-breakaway walls, NO M&E, with proper flood openings",
    53: "Non-breakaway walls, WITH M&E, with proper flood openings",
    54: "Non-breakaway walls, other configuration",
    70: "Subgrade crawlspace (no certification)",
    80: "Subgrade crawlspace (with certification)",
    90: "Elevated building with elevator shaft below BFE (no breakaway walls)",
    91: "Elevated building with elevator below BFE (with breakaway walls)",
    98: "Other obstruction configuration not listed above",
}

# ===========================================================================
# ELEVATION CERTIFICATE INDICATOR CODES
# Source: NFIP Flood Insurance Manual
# ===========================================================================
ELEVATION_CERTIFICATE_MAPPING = {
    "1": "Rated using full Elevation Certificate (EC)",
    "2": "Rated using partial EC / Elevation Certificate on file",
    "3": "Rated without Elevation Certificate — pre-FIRM standard rate",
    "4": "Rated without Elevation Certificate — post-FIRM provisional rate",
    "A": "Rated using Risk Rating 2.0 — Elevation Certificate Used",
    "B": "Rated using Risk Rating 2.0 — No Elevation Certificate Required",
    "C": "Rated using Risk Rating 2.0 — Elevation Certificate Submitted but Not Required",
    "D": "Rated using Risk Rating 2.0 — Grandfathered Rate",
    "E": "Rated using Risk Rating 2.0 — Newly Mapped Rate",
}

# ===========================================================================
# BUILDING DEDUCTIBLE CODES
# Source: NFIP Flood Insurance Manual
# ===========================================================================
DEDUCTIBLE_CODE_MAPPING = {
    "0": "$500 deductible",
    "1": "$1,000 deductible",
    "2": "$2,000 deductible",
    "3": "$3,000 deductible",
    "4": "$4,000 deductible",
    "5": "$5,000 deductible",
    "A": "$10,000 deductible",
    "B": "$20,000 deductible",
    "C": "$25,000 deductible",
    "D": "$30,000 deductible",
    "E": "$50,000 deductible",
}

# ===========================================================================
# CONDOMINIUM COVERAGE TYPE CODES
# Source: NFIP Flood Insurance Manual
# ===========================================================================
CONDO_COVERAGE_MAPPING = {
    "N": "Not a condominium",
    "U": "Individual unit coverage (walls-in)",
    "A": "Association coverage (full building)",
    "H": "RCBAP — High-Rise Condominium (5+ stories)",
    "L": "RCBAP — Low-Rise Condominium (1-4 stories)",
}

# ===========================================================================
# US STATE CODES (for validation)
# ===========================================================================
US_STATE_CODES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC", "AS", "GU", "MP", "PR", "VI",
}

# ===========================================================================
# STATE-TO-REGION MAPPING (FEMA Regional Structure)
# ===========================================================================
STATE_REGION_MAPPING = {
    # Region 1: New England
    "CT": "Region 1", "ME": "Region 1", "MA": "Region 1", "NH": "Region 1",
    "RI": "Region 1", "VT": "Region 1",
    # Region 2: Northeast
    "NJ": "Region 2", "NY": "Region 2", "PR": "Region 2", "VI": "Region 2",
    # Region 3: Mid-Atlantic
    "DE": "Region 3", "DC": "Region 3", "MD": "Region 3", "PA": "Region 3",
    "VA": "Region 3", "WV": "Region 3",
    # Region 4: Southeast
    "AL": "Region 4", "FL": "Region 4", "GA": "Region 4", "KY": "Region 4",
    "MS": "Region 4", "NC": "Region 4", "SC": "Region 4", "TN": "Region 4",
    # Region 5: Great Lakes
    "IL": "Region 5", "IN": "Region 5", "MI": "Region 5", "MN": "Region 5",
    "OH": "Region 5", "WI": "Region 5",
    # Region 6: South Central
    "AR": "Region 6", "LA": "Region 6", "NM": "Region 6", "OK": "Region 6",
    "TX": "Region 6",
    # Region 7: Midwest
    "IA": "Region 7", "KS": "Region 7", "MO": "Region 7", "NE": "Region 7",
    # Region 8: Mountain
    "CO": "Region 8", "MT": "Region 8", "ND": "Region 8", "SD": "Region 8",
    "UT": "Region 8", "WY": "Region 8",
    # Region 9: Pacific
    "AZ": "Region 9", "CA": "Region 9", "HI": "Region 9", "NV": "Region 9",
    "AS": "Region 9", "GU": "Region 9", "MP": "Region 9",
    # Region 10: Pacific Northwest
    "AK": "Region 10", "ID": "Region 10", "OR": "Region 10", "WA": "Region 10",
}

# ===========================================================================
# COMPREHENSIVE MAPPINGS DICTIONARY (used by the Semantic Ingetion Framework)
# ===========================================================================
ALL_CODE_MAPPINGS = {
    "ratedFloodZone": FLOOD_ZONE_MAPPING,
    "occupancyType": OCCUPANCY_TYPE_MAPPING,
    "crsClassificationCode": CRS_CLASS_MAPPING,
    "crsClassCode": CRS_CLASS_MAPPING,
    "basementEnclosureCrawlspaceType": BASEMENT_TYPE_MAPPING,
    "locationOfContents": CONTENTS_LOCATION_MAPPING,
    "numberOfFloorsInTheInsuredBuilding": FLOORS_MAPPING,
    "numberOfFloorsInInsuredBuilding": FLOORS_MAPPING,
    "obstructionType": OBSTRUCTION_TYPE_MAPPING,
    "elevationCertificateIndicator": ELEVATION_CERTIFICATE_MAPPING,
    "buildingDeductibleCode": DEDUCTIBLE_CODE_MAPPING,
    "contentsDeductibleCode": DEDUCTIBLE_CODE_MAPPING,
    "condominiumCoverageTypeCode": CONDO_COVERAGE_MAPPING,
}

# ===========================================================================
# FIELD CATEGORIZATION (used to group glossary entries)
# ===========================================================================
FIELD_CATEGORIES = {
    "Financial — Claims": [
        "amountPaidOnBuildingClaim", "amountPaidOnContentsClaim",
        "amountPaidOnIncreasedCostOfComplianceClaim",
        "amountPaidOnContentReserveFund", "amountPaidOnBuildingReserveFund",
        "totalBuildingInsuranceCoverage", "totalContentsInsuranceCoverage",
        "buildingDeductibleCode", "contentsDeductibleCode",
    ],
    "Financial — Premium": [
        "federalPolicyFee", "hfiaaSurcharge",
        "communityRatingSystemDiscount", "crsClassificationCode",
    ],
    "Geospatial — Location": [
        "state", "countyCode", "censusTract", "zipCode",
        "latitude", "longitude", "fipsCountyCode", "reportedCity",
        "communityIdNumber", "communityName", "censusBlockGroup",
    ],
    "Geospatial — Flood Hazard": [
        "ratedFloodZone", "floodZone", "baseFloodElevation",
        "elevationDifference", "lowestFloorElevation", "lowestAdjacentGrade",
    ],
    "Building — Structure": [
        "numberOfFloorsInTheInsuredBuilding", "numberOfFloorsInInsuredBuilding",
        "basementEnclosureCrawlspaceType", "obstructionType",
        "elevatedBuildingIndicator", "occupancyType",
        "locationOfContents", "construction",
    ],
    "Building — Attributes": [
        "agricultureStructureIndicator", "houseWorship", "houseOfWorshipIndicator",
        "nonProfitIndicator", "condominiumCoverageTypeCode",
        "primaryResidenceIndicator",
    ],
    "Building — Construction": [
        "originalConstructionDate", "originalNBDate",
        "postFIRMConstructionIndicator",
    ],
    "Policy — Temporal": [
        "policyEffectiveDate", "policyTerminationDate",
        "cancellationDateOfFloodPolicy", "dateOfLoss",
        "asOfDate", "mostRecentDateofLoss",
    ],
    "Policy — Identifiers": [
        "id", "policyNumber", "claimNumber", "policyCount",
    ],
    "Risk — Rating": [
        "elevationCertificateIndicator", "floodInsurancePaymentReformActIndicator",
        "crsClassCode", "crsClassificationCode",
    ],
    "Claims — Repetitive Loss": [
        "nfipRl", "nfipSrl", "fmaRl", "fmaSrl",
        "mitigatedIndicator", "insuredIndicator",
        "totalLosses",
    ],
}

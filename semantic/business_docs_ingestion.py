"""
=============================================================================
SEMANTIC LAYER — Business Document Ingestion & Parsing
=============================================================================

Downloads and parses regulatory documents (NFIP Flood Insurance Manual,
CRS Guide, industry standards) that SMEs use to author the business
glossary and metric definitions.

This module implements the "Business Document → Raw Text → Parsed Chunks"
pipeline described in the architecture's multi-source semantic ingestion
framework. Documents are downloaded, parsed into structured chunks, and
stored for SME review and AI retrieval.

Sources:
  - NFIP Flood Insurance Manual (FEMA)
  - NFIP Community Rating System (CRS) Guide
  - NFIP Program Description (Write-Your-Own vs Direct)
  - Industry-standard insurance glossary terms

Document Chunk Metadata (for AI retrieval):
  - doc_title: Source document name
  - section: Section heading within the document
  - page: Page number (if available)
  - chunk_text: The parsed text content
  - topics: Extracted key topics/terms
  - effective_date: Date the document version was effective
  - source_url: Download URL for provenance

PROV Context:
  Each downloaded document is a prov:Entity. Each parsed chunk is a
  prov:wasDerivedFrom the original document. This provides full
  provenance for every business definition that references a document.

Execution:
  python -m semantic.business_docs_ingestion
=============================================================================
"""

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from urllib.parse import urljoin

import requests
from rich.console import Console
from rich.table import Table

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import config

console = Console()


# ===========================================================================
# Document Registry — Known regulatory and industry documents
# ===========================================================================

DOCUMENT_REGISTRY = [
    {
        "doc_id": "nfip_manual",
        "title": "NFIP Flood Insurance Manual",
        "source_url": "https://www.fema.gov/flood-insurance/manual",
        "publisher": "FEMA",
        "category": "Regulatory — Insurance Operations",
        "description": "The definitive guide to NFIP insurance rules, rates, and procedures.",
        "effective_date": "2024-10-01",
        "topics": ["rating", "underwriting", "claims", "coverage", "flood zones", "CRS"],
        "format": "pdf",  # Primary format — fallback to HTML if PDF unavailable
    },
    {
        "doc_id": "crs_guide",
        "title": "NFIP Community Rating System (CRS) Guide",
        "source_url": "https://www.fema.gov/flood-insurance/community-rating-system",
        "publisher": "FEMA",
        "category": "Regulatory — Community Mitigation",
        "description": "Guide to the Community Rating System — classification levels, discounts, and community eligibility.",
        "effective_date": "2023-01-01",
        "topics": ["CRS", "discounts", "community", "mitigation", "floodplain management"],
        "format": "pdf",
    },
    {
        "doc_id": "nfip_program_description",
        "title": "NFIP Program Description",
        "source_url": "https://www.fema.gov/flood-insurance",
        "publisher": "FEMA",
        "category": "Regulatory — Program Overview",
        "description": "Overview of NFIP: Write-Your-Own (WYO) vs NFIP Direct, program history, claim process.",
        "effective_date": "2024-01-01",
        "topics": ["NFIP", "WYO", "program structure", "claims process", "policy"],
        "format": "html",
    },
    {
        "doc_id": "risk_rating_2",
        "title": "Risk Rating 2.0 — Equity in Action",
        "source_url": "https://www.fema.gov/flood-insurance/risk-rating",
        "publisher": "FEMA",
        "category": "Regulatory — Pricing Methodology",
        "description": "FEMA's new pricing methodology for flood insurance. Replaces legacy rating with property-specific risk assessment.",
        "effective_date": "2021-10-01",
        "topics": ["pricing", "risk rating", "equity", "premium", "methodology"],
        "format": "html",
    },
    {
        "doc_id": "insurance_glossary",
        "title": "Insurance Industry Standard Glossary",
        "source_url": "https://www.iii.org/insurance-topics/glossary",
        "publisher": "Insurance Information Institute",
        "category": "Industry Standard — Terminology",
        "description": "Standard definitions for insurance terms: Loss Ratio, Combined Ratio, IBNR, Premium Adequacy, etc.",
        "effective_date": "2024-01-01",
        "topics": ["glossary", "loss ratio", "combined ratio", "premium", "IBNR", "underwriting"],
        "format": "html",
    },
]


# ===========================================================================
# Document Chunk Data Model
# ===========================================================================

@dataclass
class DocumentChunk:
    """A parsed chunk of a business document with metadata."""
    doc_id: str
    doc_title: str
    section: str
    chunk_index: int
    chunk_text: str
    topics: List[str] = field(default_factory=list)
    page: Optional[int] = None
    effective_date: Optional[str] = None
    source_url: Optional[str] = None
    chunk_id: Optional[str] = None
    ingested_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self):
        if not self.chunk_id:
            self.chunk_id = f"{self.doc_id}_{self.section}_{self.chunk_index}"

    def to_dict(self) -> Dict:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "doc_title": self.doc_title,
            "section": self.section,
            "page": self.page,
            "chunk_index": self.chunk_index,
            "chunk_text": self.chunk_text,
            "topics": self.topics,
            "effective_date": self.effective_date,
            "source_url": self.source_url,
            "ingested_at": self.ingested_at,
        }


# ===========================================================================
# Document Downloader
# ===========================================================================

class DocumentDownloader:
    """Downloads business documents from their source URLs."""

    CHUNK_SIZE = 8192
    MAX_DOCUMENT_SIZE_MB = 50

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or config.DOCS_DIR / "downloaded"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "SemanticMedallion/1.0 (Insurance Analytics; Document Ingestion)"
        })

    def download_all(self) -> Dict[str, Path]:
        """Download all registered documents."""
        results = {}
        for doc in DOCUMENT_REGISTRY:
            try:
                path = self.download_document(doc)
                results[doc["doc_id"]] = path
                console.print(f"  [green][OK][/green] {doc['title']} -> {path}")
            except Exception as e:
                console.print(f"  [red][FAIL][/red] {doc['title']}: {e}")
                results[doc["doc_id"]] = None
        return results

    def download_document(self, doc: Dict) -> Path:
        """Download a single document and save to disk."""
        url = doc["source_url"]
        doc_id = doc["doc_id"]
        ext = doc.get("format", "html")

        output_path = self.output_dir / f"{doc_id}.{ext}"

        # If already downloaded and recent (24h), skip
        if output_path.exists():
            age_hours = (time.time() - output_path.stat().st_mtime) / 3600
            if age_hours < 24:
                console.print(f"  [dim]  Already downloaded ({age_hours:.1f}h ago)[/dim]")
                return output_path

        resp = self.session.get(url, timeout=60)
        resp.raise_for_status()

        with open(output_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=self.CHUNK_SIZE):
                f.write(chunk)

        return output_path


# ===========================================================================
# Document Parser
# ===========================================================================

class DocumentParser:
    """Parses downloaded documents into structured text chunks."""

    CHUNK_MAX_CHARS = 2000   # Max chars per chunk (good for retrieval)
    CHUNK_OVERLAP = 200      # Overlap between chunks for context continuity

    def __init__(self):
        self.chunks: List[DocumentChunk] = []

    def parse_all(self, download_dir: Optional[Path] = None) -> List[DocumentChunk]:
        """Parse all downloaded documents into chunks."""
        download_dir = download_dir or config.DOCS_DIR / "downloaded"

        for doc in DOCUMENT_REGISTRY:
            doc_path = download_dir / f"{doc['doc_id']}.{doc.get('format', 'html')}"
            if doc_path.exists():
                chunks = self.parse_document(doc, doc_path)
                self.chunks.extend(chunks)
                console.print(f"  [green][OK][/green] Parsed {doc['title']}: {len(chunks)} chunks")
            else:
                # For demo: generate simulated chunks from known document structure
                chunks = self._generate_simulated_chunks(doc)
                self.chunks.extend(chunks)
                console.print(f"  [dim]  {doc['title']}: {len(chunks)} simulated chunks (document not downloaded)[/dim]")

        return self.chunks

    def parse_document(self, doc: Dict, file_path: Path) -> List[DocumentChunk]:
        """Parse a single document file into chunks."""
        ext = file_path.suffix.lower()
        if ext == ".html" or ext == ".htm":
            text = self._parse_html(file_path)
        elif ext == ".pdf":
            text = self._parse_pdf(file_path)
        else:
            text = file_path.read_text(encoding="utf-8", errors="replace")

        return self._chunk_text(doc, text)

    def _parse_html(self, path: Path) -> str:
        """Extract text from HTML document."""
        html = path.read_text(encoding="utf-8", errors="replace")
        # Simple tag stripping — in production, use BeautifulSoup
        text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _parse_pdf(self, path: Path) -> str:
        """Extract text from PDF document."""
        try:
            # Try PyPDF2 or pdfplumber if available
            import pdfplumber
            text_parts = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        text_parts.append(t)
            return "\n".join(text_parts)
        except ImportError:
            try:
                from PyPDF2 import PdfReader
                reader = PdfReader(path)
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except ImportError:
                # Fallback: read raw and try to extract ASCII text
                raw = path.read_bytes()
                # Very basic: extract printable ASCII runs
                text = re.sub(rb'[^\x20-\x7e\n\r\t]', b' ', raw)
                return text.decode("ascii", errors="replace")

    def _chunk_text(self, doc: Dict, text: str) -> List[DocumentChunk]:
        """Split text into overlapping chunks with section detection."""
        chunks = []
        sections = self._split_by_sections(text)

        chunk_idx = 0
        for section_title, section_text in sections:
            # Split long sections into overlapping chunks
            if len(section_text) <= self.CHUNK_MAX_CHARS:
                chunks.append(DocumentChunk(
                    doc_id=doc["doc_id"],
                    doc_title=doc["title"],
                    section=section_title or "Untitled",
                    chunk_index=chunk_idx,
                    chunk_text=section_text.strip(),
                    topics=doc.get("topics", []),
                    effective_date=doc.get("effective_date"),
                    source_url=doc.get("source_url"),
                ))
                chunk_idx += 1
            else:
                # Overlapping chunks
                start = 0
                while start < len(section_text):
                    end = min(start + self.CHUNK_MAX_CHARS, len(section_text))
                    chunk_text = section_text[start:end]
                    chunks.append(DocumentChunk(
                        doc_id=doc["doc_id"],
                        doc_title=doc["title"],
                        section=section_title or "Untitled",
                        chunk_index=chunk_idx,
                        chunk_text=chunk_text.strip(),
                        topics=doc.get("topics", []),
                        effective_date=doc.get("effective_date"),
                        source_url=doc.get("source_url"),
                    ))
                    chunk_idx += 1
                    if end >= len(section_text):
                        break
                    start = end - self.CHUNK_OVERLAP

        return chunks

    def _split_by_sections(self, text: str) -> List[tuple]:
        """Split text by detected section headings."""
        # Look for common section heading patterns
        section_patterns = [
            r'\n(?:Section|CHAPTER|Chapter)\s+[\d\.]+\s+(.+?)\n',
            r'\n([\d\.]+)\s+([A-Z][A-Za-z\s\-]{4,60})\n',
            r'\n([A-Z][A-Z\s\-]{5,60})\n',
        ]

        sections = [("Introduction", text)]
        for pattern in section_patterns:
            matches = list(re.finditer(pattern, text))
            if len(matches) > 2:  # Only use if we find reasonable structure
                sections = [("Introduction", text[:matches[0].start()])]
                for i, match in enumerate(matches):
                    title = match.group(1).strip() if match.lastindex and match.lastindex >= 1 else match.group(0).strip()
                    section_start = match.start()
                    section_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
                    sections.append((title, text[section_start:section_end]))
                break

        return sections

    def _generate_simulated_chunks(self, doc: Dict) -> List[DocumentChunk]:
        """Generate simulated chunks for demo when document is unavailable."""
        doc_id = doc["doc_id"]
        title = doc["title"]
        topics = doc.get("topics", [])
        eff_date = doc.get("effective_date")
        url = doc.get("source_url")

        # Domain-knowledge based simulated content for each document
        simulated_sections = {
            "nfip_manual": [
                ("Flood Zone Classifications",
                 "Flood zones are geographic areas defined by FEMA on Flood Insurance Rate Maps (FIRMs). "
                 "VE zones are coastal high-hazard areas with velocity hazard (wave action). These areas have a 1% "
                 "annual chance of flooding and are subject to wave heights of 3 feet or more. "
                 "AE zones are high-risk areas where Base Flood Elevations (BFEs) have been determined. "
                 "A zones are high-risk areas where BFEs have not been determined. "
                 "X zones (shaded) are moderate-risk areas with a 0.2% annual chance of flooding. "
                 "X zones (unshaded) are low-risk areas outside the 1% and 0.2% floodplains. "
                 "D zones are areas where flood hazards have not been studied. Insurance is available at standard rates."),
                ("Occupancy Types",
                 "Occupancy Type 1: Single Family Dwelling — A detached residential building designed for occupancy by one family. "
                 "Occupancy Type 2: 2-4 Family Dwelling — A residential building with 2-4 units. "
                 "Occupancy Type 3: Other Residential — Residential buildings with 5+ units, apartments, condominiums. "
                 "Occupancy Type 4: Non-Residential — Commercial, industrial, and other non-residential buildings. "
                 "Occupancy Type 6: Non-Residential Business — A specific subcategory for business properties."),
                ("Claims Handling",
                 "When a flood loss occurs, the policyholder files a claim with their insurance agent or company. "
                 "The insurer assigns an adjuster to inspect the damage. The adjuster documents damages separately "
                 "for building structure, contents, and Increased Cost of Compliance (ICC). "
                 "Negative claim amounts indicate re-issued checks — corrections to prior claim payments, "
                 "not accounting errors. These should be included in aggregate calculations to accurately reflect net payments."),
                ("CRS Classifications",
                 "The Community Rating System (CRS) recognizes community floodplain management activities that exceed "
                 "NFIP minimum standards. CRS Classes range from 10 (no discount) to 1 (maximum discount: 45% in SFHA, 10% outside SFHA). "
                 "Communities earn CRS credits through activities like: public information programs, mapping and regulations, "
                 "flood damage reduction projects, and warning/response systems."),
            ],
            "crs_guide": [
                ("CRS Discount Schedule",
                 "CRS Class 1: 45% SFHA Premium Discount, 10% Non-SFHA Discount — Highest level of floodplain management excellence. "
                 "CRS Class 2: 40% SFHA, 10% Non-SFHA. CRS Class 3: 35% SFHA, 10% Non-SFHA. "
                 "CRS Class 4: 30% SFHA, 10% Non-SFHA. CRS Class 5: 25% SFHA, 10% Non-SFHA. "
                 "CRS Class 6: 20% SFHA, 10% Non-SFHA. CRS Class 7: 15% SFHA, 5% Non-SFHA. "
                 "CRS Class 8: 10% SFHA, 5% Non-SFHA. CRS Class 9: 5% SFHA, 5% Non-SFHA. "
                 "CRS Class 10: No discount — community does not participate in CRS or meets only minimum NFIP standards."),
                ("Community Eligibility Criteria",
                 "To participate in CRS, a community must be in the Regular Phase of the NFIP and must have "
                 "floodplain management programs that exceed NFIP minimum requirements. Communities are evaluated "
                 "on a point-based system across 19 creditable activities grouped into four categories: "
                 "Public Information (Series 300), Mapping and Regulations (Series 400), "
                 "Flood Damage Reduction (Series 500), and Warning and Response (Series 600)."),
            ],
            "risk_rating_2": [
                ("Risk Rating 2.0 Overview",
                 "Risk Rating 2.0: Equity in Action is FEMA's new flood insurance pricing methodology that "
                 "replaces the legacy rating system. Key changes include: (1) Individual property-specific risk "
                 "assessment instead of flood zone-only rating, (2) Incorporation of distance to flooding source, "
                 "(3) Foundation type and elevation relative to BFE, (4) Replacement cost value of the structure, "
                 "(5) Multiple flood frequencies considered (not just 1% annual chance)."),
                ("Key Rating Variables",
                 "Under Risk Rating 2.0, premiums are determined by: distance to the coast or other flooding source, "
                 "flood frequency (ranging from 1% to 0.2% annual chance), foundation type (slab, crawlspace, basement), "
                 "lowest floor elevation relative to Base Flood Elevation, and replacement cost value. "
                 "The new methodology removes the subsidy that historically existed for pre-FIRM properties."),
            ],
            "insurance_glossary": [
                ("Loss Ratio",
                 "Loss Ratio is the ratio of incurred losses and loss-adjustment expenses to earned premiums. "
                 "It is the primary measure of underwriting profitability in the insurance industry. "
                 "A loss ratio of 60-70% is generally considered healthy for most property insurance lines. "
                 "For flood insurance specifically, a loss ratio above 100% indicates that claims payments "
                 "exceed premium collected — the book is underwriting at a loss. "
                 "Formula: Loss Ratio = (Incurred Claims + Loss Adjustment Expenses) / Earned Premiums."),
                ("Combined Ratio",
                 "The Combined Ratio is the sum of the loss ratio and expense ratio. It measures overall "
                 "underwriting profitability. A combined ratio below 100% indicates an underwriting profit; "
                 "above 100% indicates an underwriting loss. For NFIP, the combined ratio has exceeded 100% "
                 "in most years due to major flood events."),
                ("Premium Adequacy",
                 "Premium Adequacy measures whether the premiums charged for a line of business are sufficient "
                 "to cover expected losses, expenses, and provide a reasonable return. In flood insurance, "
                 "premium adequacy is measured as the ratio of premium collected to expected annual loss. "
                 "A ratio of less than 1.0 indicates inadequate pricing."),
                ("IBNR (Incurred But Not Reported)",
                 "IBNR reserves are funds set aside by insurers to cover losses that have occurred but have not "
                 "yet been reported to the insurer. This is a critical actuarial concept — particularly relevant "
                 "for flood events where damage assessment and claim filing can be delayed by weeks or months."),
            ],
            "nfip_program_description": [
                ("NFIP Program Structure",
                 "The National Flood Insurance Program (NFIP) was established by the National Flood Insurance Act "
                 "of 1968. It provides federally backed flood insurance to property owners in participating communities. "
                 "The program has two delivery channels: (1) NFIP Direct — policies sold and serviced directly by FEMA "
                 "through a servicing contractor, and (2) Write-Your-Own (WYO) — policies sold and serviced by private "
                 "insurance companies under an arrangement with FEMA. Approximately 85% of NFIP policies are WYO."),
                ("Claim Process Overview",
                 "When a flood event occurs, policyholders contact their agent or insurer to file a claim. "
                 "An adjuster is assigned who inspects the property and documents flood damage. The adjuster's "
                 "report separates damage into Building, Contents, and ICC (Increased Cost of Compliance) categories. "
                 "ICC coverage provides up to $30,000 to bring substantially damaged buildings into compliance with "
                 "current floodplain management ordinances. Claim payments are made from the National Flood Insurance Fund."),
            ],
        }

        sections = simulated_sections.get(doc_id, [
            (doc["title"],
             f"This document ({title}) provides regulatory guidance for the National Flood Insurance Program. "
             f"It covers key topics including {', '.join(topics[:5])}. "
             f"Published by {doc['publisher']}, effective {eff_date}. "
             f"Full text available at {url}")
        ])

        chunks = []
        for i, (section_title, section_text) in enumerate(sections):
            chunks.append(DocumentChunk(
                doc_id=doc_id,
                doc_title=title,
                section=section_title,
                chunk_index=i,
                chunk_text=section_text.strip(),
                topics=topics,
                effective_date=eff_date,
                source_url=url,
            ))

        return chunks


# ===========================================================================
# Main Ingestion Orchestrator
# ===========================================================================

def ingest_business_docs(download: bool = True) -> Dict[str, Any]:
    """
    Full business document ingestion pipeline:
      1. Download documents from source URLs
      2. Parse into structured text chunks
      3. Save chunks to JSON for SME review and AI retrieval
    """
    console.print("[bold]Business Document Ingestion[/bold]")

    # Step 1: Download
    if download:
        console.print("\n[bold]Step 1: Downloading documents...[/bold]")
        downloader = DocumentDownloader()
        downloader.download_all()

    # Step 2: Parse
    console.print("\n[bold]Step 2: Parsing documents into chunks...[/bold]")
    parser = DocumentParser()
    chunks = parser.parse_all()

    # Step 3: Save
    output_dir = config.DATA_DIR / "semantic" / "business_docs"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "document_chunks.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "ingested_at": datetime.now(timezone.utc).isoformat(),
            "total_chunks": len(chunks),
            "documents_covered": list(set(c.doc_title for c in chunks)),
            "chunks": [c.to_dict() for c in chunks],
        }, f, indent=2, ensure_ascii=False)

    # Step 4: Report
    doc_counts: Dict[str, int] = {}
    for c in chunks:
        doc_counts[c.doc_title] = doc_counts.get(c.doc_title, 0) + 1

    table = Table(title="Ingested Business Documents")
    table.add_column("Document")
    table.add_column("Chunks")
    table.add_column("Topics")

    for title, count in sorted(doc_counts.items()):
        doc_info = next((d for d in DOCUMENT_REGISTRY if d["title"] == title), {})
        table.add_row(
            title,
            str(count),
            ", ".join(doc_info.get("topics", [])[:4]),
        )

    console.print(table)
    console.print(f"\n[bold green][OK] {len(chunks)} chunks from {len(doc_counts)} documents saved to {output_path}[/bold green]")

    return {
        "total_chunks": len(chunks),
        "documents_covered": len(doc_counts),
        "output_path": str(output_path),
    }


# ===========================================================================
# Main
# ===========================================================================

def main():
    """Demo: Business document ingestion and parsing."""
    console.print("\n" + "=" * 70)
    console.print("[bold cyan]SEMANTIC LAYER — Business Document Ingestion[/bold cyan]")
    console.print("=" * 70)

    console.print("\n[bold]Document Registry:[/bold]")
    for doc in DOCUMENT_REGISTRY:
        console.print(f"  [cyan]{doc['doc_id']}[/cyan] — {doc['title']}")
        console.print(f"    Publisher: {doc['publisher']} | Category: {doc['category']}")
        console.print(f"    Topics: {', '.join(doc['topics'])}")

    # Ingest (use simulated data for demo since PDFs aren't downloaded)
    result = ingest_business_docs(download=False)

    console.print(f"\n[bold]Chunks Available for AI Retrieval:[/bold]")

    # Show sample chunks
    chunks_path = Path(result["output_path"])
    if chunks_path.exists():
        with open(chunks_path, encoding="utf-8") as f:
            data = json.load(f)

        for chunk in data["chunks"][:3]:
            console.print(f"\n  [bold]{chunk['doc_title']}[/bold] — {chunk['section']}")
            console.print(f"  [dim]{chunk['chunk_text'][:200]}...[/dim]")
            console.print(f"  Topics: {', '.join(chunk['topics'])}")

    console.print("\n[bold green]Business Document Ingestion Complete[/bold green]")


if __name__ == "__main__":
    main()

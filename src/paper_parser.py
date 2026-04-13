"""Extract structured information from PubMed article metadata for the selection pipeline."""

import re
from dataclasses import dataclass, field, asdict


@dataclass
class PaperCandidate:
    """A candidate paper for the reproducibility study."""
    pmid: str
    doi: str = ""
    pmc_id: str = ""
    title: str = ""
    abstract: str = ""
    journal: str = ""
    authors: list[str] = field(default_factory=list)
    publication_date: str = ""
    mesh_terms: list[str] = field(default_factory=list)
    article_types: list[str] = field(default_factory=list)
    affiliations: list[str] = field(default_factory=list)

    # Classification fields (populated by pipeline)
    funding_type: str = ""  # "intramural" or "extramural"
    modality: str = ""
    modality_label: str = ""
    is_computational: bool = True
    modality_confidence: float = 0.0

    # Data availability signals
    has_data_availability_statement: bool = False
    data_repo_mentions: list[str] = field(default_factory=list)
    code_repo_mentions: list[str] = field(default_factory=list)
    has_dbgap_reference: bool = False

    # Selection metadata
    data_availability_score: float = 0.0
    selected: bool = False
    selection_reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def parse_pubmed_metadata(article: dict) -> PaperCandidate:
    """Parse PubMed MCP article metadata into a PaperCandidate.

    Args:
        article: Article dict from mcp pubmed get_article_metadata.

    Returns:
        PaperCandidate with basic fields populated.
    """
    ids = article.get("identifiers", {})
    pub_date = article.get("publication_date", {})

    authors = []
    for author in article.get("authors", []):
        name = f"{author.get('fore_name', '')} {author.get('last_name', '')}".strip()
        if name:
            authors.append(name)

    affiliations = []
    for author in article.get("authors", []):
        for aff in author.get("affiliations", []):
            if aff and aff not in affiliations:
                affiliations.append(aff)

    return PaperCandidate(
        pmid=ids.get("pmid", ""),
        doi=ids.get("doi", ""),
        pmc_id=ids.get("pmc", ""),
        title=article.get("title", ""),
        abstract=article.get("abstract", ""),
        journal=article.get("journal", {}).get("title", ""),
        authors=authors,
        publication_date=f"{pub_date.get('year', '')}-{pub_date.get('month', '01')}",
        mesh_terms=article.get("mesh_terms", []),
        article_types=article.get("article_types", []),
        affiliations=affiliations,
    )


def detect_funding_type(article_types: list[str], affiliations: list[str]) -> str:
    """Determine if a paper is intramural or extramural NIH.

    Args:
        article_types: PubMed publication types.
        affiliations: Author affiliations.

    Returns:
        "intramural" or "extramural".
    """
    # Publication type is the most reliable signal
    for pt in article_types:
        if "intramural" in pt.lower():
            return "intramural"

    # Check affiliations for NIH campus indicators
    nih_intramural_patterns = [
        r"National Institutes of Health.*Bethesda",
        r"NIH.*Bethesda",
        r"National Cancer Institute.*(?:Bethesda|Frederick)",
        r"National Institute of.*(?:Bethesda|MD)",
        r"NHLBI|NIAID|NIMH|NINDS|NCI|NIDDK|NEI|NICHD",
    ]
    aff_text = " ".join(affiliations)
    for pattern in nih_intramural_patterns:
        if re.search(pattern, aff_text, re.IGNORECASE):
            return "intramural"

    return "extramural"


def score_data_availability(candidate: PaperCandidate) -> float:
    """Score how likely a paper is to have accessible data.

    Higher scores = more likely to have downloadable data/code.
    Used for ranking candidates within each selection cell.
    """
    score = 0.0
    text = f"{candidate.title} {candidate.abstract}".lower()

    # Data availability statement signals
    da_phrases = [
        "data availability", "data and code availability",
        "publicly available", "openly available",
        "deposited in", "available at", "available from",
    ]
    for phrase in da_phrases:
        if phrase in text:
            score += 2.0
            candidate.has_data_availability_statement = True
            break

    # Repository mentions (strong signal)
    repo_keywords = {
        "GEO": ["geo", "gene expression omnibus", "gse"],
        "SRA": ["sra", "sequence read archive", "srr", "prjna"],
        "Zenodo": ["zenodo"],
        "Figshare": ["figshare"],
        "Dryad": ["dryad"],
        "GitHub": ["github.com", "github"],
        "OpenNeuro": ["openneuro"],
        "TCIA": ["cancer imaging archive", "tcia"],
        "PhysioNet": ["physionet"],
    }
    for repo_name, keywords in repo_keywords.items():
        for kw in keywords:
            if kw in text:
                score += 3.0
                if repo_name not in candidate.data_repo_mentions:
                    candidate.data_repo_mentions.append(repo_name)
                break

    # Code repository mentions
    if "github" in text:
        score += 2.0
        if "GitHub" not in candidate.code_repo_mentions:
            candidate.code_repo_mentions.append("GitHub")

    # PMC full text available (needed for detailed extraction)
    if candidate.pmc_id:
        score += 1.0

    # Open access signal
    if "open access" in text:
        score += 0.5

    candidate.data_availability_score = score
    return score


def detect_dbgap_references(text: str) -> bool:
    """Check if text mentions dbGaP or controlled-access data."""
    patterns = [
        r"dbGaP",
        r"dbgap",
        r"phs\d{6}",
        r"controlled.access",
        r"data use agreement",
        r"data use committee",
    ]
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False

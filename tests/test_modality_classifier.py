"""Tests for the modality classifier."""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.modality_classifier import classify_paper, is_computational, detect_dbgap


class TestClassifyPaper:
    def test_genomics_abstract(self):
        abstract = (
            "We performed single-cell RNA-seq on 50,000 cells from human cortex "
            "using 10x Genomics Chromium. Differential expression analysis revealed "
            "novel cell type markers in the developing brain."
        )
        result = classify_paper(abstract)
        assert result["modality"] == "genomics_omics"
        assert result["is_computational"] is True
        assert result["confidence"] > 0.0

    def test_imaging_abstract(self):
        abstract = (
            "We developed a deep learning model for automated segmentation of brain "
            "MRI scans. The model was trained on 1,200 T1-weighted MRI images from "
            "the ADNI cohort and achieved a Dice score of 0.94."
        )
        result = classify_paper(abstract)
        assert result["modality"] == "imaging"
        assert result["is_computational"] is True

    def test_wet_lab_abstract(self):
        abstract = (
            "We used CRISPR-Cas9 to knock out the TP53 gene in HeLa cell culture. "
            "Western blot analysis confirmed protein loss. Flow cytometry showed "
            "increased apoptosis in knockout cells compared to wild-type."
        )
        result = classify_paper(abstract)
        assert result["modality"] == "wet_lab"
        assert result["is_computational"] is False

    def test_epidemiology_abstract(self):
        abstract = (
            "This population-based surveillance study examined the incidence and "
            "risk factors for type 2 diabetes across 12 US states from 2018-2024. "
            "Age-adjusted prevalence rates were computed using CDC WONDER data."
        )
        result = classify_paper(abstract)
        assert result["modality"] == "epidemiology"

    def test_clinical_ehr_abstract(self):
        abstract = (
            "We conducted a retrospective cohort study using electronic health records "
            "from 3 hospital systems. The EHR-derived phenotype for heart failure "
            "was validated against chart review with PPV of 0.89."
        )
        result = classify_paper(abstract)
        assert result["modality"] == "clinical_ehr"

    def test_mesh_terms_boost(self):
        abstract = "A study of gene expression patterns."  # vague
        mesh = ["Whole Genome Sequencing", "Genomics"]
        result = classify_paper(abstract, mesh_terms=mesh)
        assert result["modality"] == "genomics_omics"
        # MeSH terms should give higher confidence than abstract-only
        assert result["scores"]["genomics_omics"] > 0

    def test_empty_abstract(self):
        result = classify_paper("")
        assert result["modality"] == "unknown"
        assert result["confidence"] == 0.0


class TestIsComputational:
    def test_genomics(self):
        assert is_computational("genomics_omics") is True

    def test_wet_lab(self):
        assert is_computational("wet_lab") is False

    def test_unknown(self):
        assert is_computational("nonexistent") is True


class TestDetectDbgap:
    def test_dbgap_mention(self):
        assert detect_dbgap("Data available through dbGaP under phs001234") is True

    def test_controlled_access(self):
        assert detect_dbgap("Requires controlled access via data use agreement") is True

    def test_no_dbgap(self):
        assert detect_dbgap("Data freely available on GEO under GSE123456") is False

    def test_phs_accession(self):
        assert detect_dbgap("Accession phs000123") is True

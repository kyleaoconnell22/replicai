"""Tests for the scoring engine."""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scoring_engine import (
    create_score_record, set_dimension_score, finalize_scores, get_rubric_criteria,
)


class TestCreateScoreRecord:
    def test_computational_paper(self):
        record = create_score_record("12345", "10.1234/test", "genomics_omics",
                                     "intramural", is_computational=True)
        assert record["pmid"] == "12345"
        assert record["modality"] == "genomics_omics"
        assert record["funding_type"] == "intramural"
        # All 5 dimensions should be applicable
        for dim in record["dimensions"].values():
            assert dim["applicable"] is True
            assert dim["score"] is None

    def test_wet_lab_paper(self):
        record = create_score_record("67890", "10.5678/test", "wet_lab",
                                     "extramural", is_computational=False)
        # D1-D3 applicable, D4-D5 not
        assert record["dimensions"]["D1_data_findable"]["applicable"] is True
        assert record["dimensions"]["D2_data_accessible"]["applicable"] is True
        assert record["dimensions"]["D3_code_methods_available"]["applicable"] is True
        assert record["dimensions"]["D4_environment_reconstructable"]["applicable"] is False
        assert record["dimensions"]["D5_results_match"]["applicable"] is False


class TestSetDimensionScore:
    def test_valid_score(self):
        record = create_score_record("12345", "", "imaging", "intramural", True)
        record = set_dimension_score(record, "D1_data_findable", 2,
                                     "GEO accession found and verified",
                                     evidence=["GSE123456"],
                                     confidence=0.95)
        assert record["dimensions"]["D1_data_findable"]["score"] == 2
        assert record["dimensions"]["D1_data_findable"]["justification"] == "GEO accession found and verified"
        assert record["dimensions"]["D1_data_findable"]["evidence"] == ["GSE123456"]

    def test_invalid_score_value(self):
        record = create_score_record("12345", "", "imaging", "intramural", True)
        with pytest.raises(ValueError, match="Score must be 0, 1, or 2"):
            set_dimension_score(record, "D1_data_findable", 3, "invalid")

    def test_score_na_dimension(self):
        record = create_score_record("12345", "", "wet_lab", "extramural", False)
        with pytest.raises(ValueError, match="N/A"):
            set_dimension_score(record, "D4_environment_reconstructable", 1, "should fail")


class TestFinalizeScores:
    def test_computational_full_score(self):
        record = create_score_record("12345", "", "genomics_omics", "intramural", True)
        for dim in ["D1_data_findable", "D2_data_accessible", "D3_code_methods_available",
                     "D4_environment_reconstructable", "D5_results_match"]:
            record = set_dimension_score(record, dim, 2, "Perfect")

        record = finalize_scores(record, duration_minutes=10.0)
        assert record["total_score"] == 10
        assert record["max_possible_score"] == 10
        assert record["reproducibility_percentage"] == 100.0

    def test_wet_lab_full_score(self):
        record = create_score_record("12345", "", "wet_lab", "extramural", False)
        for dim in ["D1_data_findable", "D2_data_accessible", "D3_code_methods_available"]:
            record = set_dimension_score(record, dim, 2, "Perfect")

        record = finalize_scores(record)
        assert record["total_score"] == 6
        assert record["max_possible_score"] == 6
        assert record["reproducibility_percentage"] == 100.0

    def test_partial_scores(self):
        record = create_score_record("12345", "", "imaging", "intramural", True)
        scores = {"D1_data_findable": 2, "D2_data_accessible": 1,
                  "D3_code_methods_available": 0, "D4_environment_reconstructable": 0,
                  "D5_results_match": 0}
        for dim, score in scores.items():
            record = set_dimension_score(record, dim, score, f"Score {score}")

        record = finalize_scores(record)
        assert record["total_score"] == 3
        assert record["max_possible_score"] == 10
        assert record["reproducibility_percentage"] == 30.0

    def test_unscored_raises(self):
        record = create_score_record("12345", "", "imaging", "intramural", True)
        set_dimension_score(record, "D1_data_findable", 2, "ok")
        # D2-D5 not scored
        with pytest.raises(ValueError, match="Unscored"):
            finalize_scores(record)


class TestGetRubricCriteria:
    def test_valid_criteria(self):
        criteria = get_rubric_criteria("D1_data_findable", 0)
        assert isinstance(criteria, list)
        assert len(criteria) > 0

    def test_invalid_dimension(self):
        with pytest.raises(ValueError):
            get_rubric_criteria("D99_fake", 0)

    def test_invalid_score(self):
        with pytest.raises(ValueError):
            get_rubric_criteria("D1_data_findable", 5)

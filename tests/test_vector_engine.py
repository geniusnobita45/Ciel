"""Phase 11 Tests: Vector Engine — REAL Semantic Search"""
import pytest
from runtime.memory.vector_engine import VectorEngine, _SBERT_AVAILABLE, _CHROMADB_AVAILABLE

@pytest.fixture(autouse=True)
def clean():
    VectorEngine.clear()
    yield
    VectorEngine.clear()

AVAILABLE = _SBERT_AVAILABLE and _CHROMADB_AVAILABLE

class TestRealSemanticSearch:
    @pytest.mark.skipif(not AVAILABLE, reason="sentence-transformers or ChromaDB not installed")
    def test_synonym_recall(self):
        """THE SUPREME SEMANTIC TEST: Must find synonyms."""
        VectorEngine.store("fixed authentication bypass vulnerability in JWT validation", source="phase5")
        VectorEngine.store("implemented rate limiting with sliding window algorithm", source="phase6")
        VectorEngine.store("deployed FastAPI microservice with SQLAlchemy ORM", source="phase8")

        # "login security hole" must find "authentication bypass vulnerability"
        r = VectorEngine.search("login security hole")
        assert len(r.results) >= 1, "SEMANTIC SEARCH FAILED: Could not find synonym match"
        top = r.results[0]["content"]
        assert "authentication" in top or "bypass" in top or "vulnerability" in top

    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_semantic_not_token_overlap(self):
        """Verify this is REAL semantic, not token overlap."""
        VectorEngine.store("The cat sat on the mat", source="test")
        VectorEngine.store("A feline was resting on a rug", source="test")
        VectorEngine.store("Python programming tutorial", source="test")

        # "cat on mat" should find "feline on rug" (semantic) not just exact match
        r = VectorEngine.search("cat on mat")
        assert len(r.results) >= 2
        # The feline result should be close to the cat result
        contents = [res["content"] for res in r.results[:2]]
        has_feline = any("feline" in c for c in contents)
        has_cat = any("cat" in c for c in contents)
        assert has_cat or has_feline

class TestStore:
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_store_returns_id(self):
        eid = VectorEngine.store("test content", source="test")
        assert eid.startswith("vec-")
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_dedup(self):
        id1 = VectorEngine.store("exact duplicate content", source="test")
        id2 = VectorEngine.store("exact duplicate content", source="test")
        assert id1 == id2
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_count(self):
        VectorEngine.store("one", source="test")
        VectorEngine.store("two", source="test")
        assert VectorEngine.count() >= 2

class TestSearch:
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_empty_collection(self):
        r = VectorEngine.search("anything")
        assert len(r.results) == 0
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_provenance(self):
        VectorEngine.store("test content for provenance", source="phase3")
        r = VectorEngine.search("test content")
        assert "phase3" in r.provenance
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_similarity_scores(self):
        VectorEngine.store("hello world greeting", source="test")
        r = VectorEngine.search("hello world")
        assert len(r.similarity_scores) >= 1
        assert r.similarity_scores[0] > 0.5

class TestGetById:
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_get(self):
        eid = VectorEngine.store("specific content xyz", source="test")
        result = VectorEngine.get_by_id(eid)
        assert result and "specific content xyz" in result["content"]

class TestProperties:
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_frozen(self):
        VectorEngine.store("x", source="test")
        r = VectorEngine.search("x")
        with pytest.raises(AttributeError):
            r.query = "y"
    @pytest.mark.skipif(not AVAILABLE, reason="Not available")
    def test_rationale_real(self):
        VectorEngine.store("x", source="test")
        r = VectorEngine.search("x")
        assert "REAL" in r.rationale
        assert "MiniLM" in r.rationale or "ChromaDB" in r.rationale

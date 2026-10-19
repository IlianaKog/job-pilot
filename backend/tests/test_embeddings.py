import pytest

from app.services.embeddings import parse_embeddings
from app.services.llm import LLMError


def test_sorts_by_index_when_present():
    payload = {"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]}
    assert parse_embeddings(payload, 2) == [[1.0], [2.0]]


def test_keeps_order_when_provider_omits_index():
    payload = {"data": [{"embedding": [1.0]}, {"embedding": [2.0]}]}
    assert parse_embeddings(payload, 2) == [[1.0], [2.0]]


def test_wrong_vector_count_is_an_error():
    with pytest.raises(LLMError):
        parse_embeddings({"data": [{"embedding": [1.0]}]}, 2)

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.tools.registry import TOOL_DEFINITIONS, execute_tool


def test_search_knowledge_tool_registered():
    names = [t["function"]["name"] for t in TOOL_DEFINITIONS]
    assert "search_knowledge" in names
    sk = next(t for t in TOOL_DEFINITIONS if t["function"]["name"] == "search_knowledge")
    assert "query" in sk["function"]["parameters"]["required"]


def test_tool_definitions_count():
    assert len(TOOL_DEFINITIONS) == 7


@pytest.mark.asyncio
async def test_search_knowledge_calls_embedding():
    """search_knowledge가 임베딩 함수를 호출하고 결과를 반환하는지 검증."""
    mock_embedding = [0.1] * 1536  # Mock embedding vector
    mock_db_results = [
        type('Row', (), {
            'title': 'PLS 규정 안내',
            'doc_type': 'regulation',
            'source': '',
            'content': '농약 허용물질목록 관리제도(PLS)는...',
            'distance': 0.15,
        })()
    ]
    
    # Patch where it's used (in knowledge.py), not where it's defined
    with patch("app.tools.knowledge.get_embedding", new_callable=AsyncMock, return_value=mock_embedding):
        # Create a proper async context manager mock
        mock_db = AsyncMock()
        mock_result = AsyncMock()
        mock_result.all = MagicMock(return_value=mock_db_results)  # Use MagicMock for sync method
        mock_db.execute = AsyncMock(return_value=mock_result)
        
        mock_session_cm = MagicMock()
        mock_session_cm.__aenter__ = AsyncMock(return_value=mock_db)
        mock_session_cm.__aexit__ = AsyncMock(return_value=None)
        
        with patch("app.tools.knowledge.async_session", return_value=mock_session_cm):
            result_str = await execute_tool("search_knowledge", {"query": "PLS 규정이란?"}, store_id=1)
            result = json.loads(result_str)
            assert isinstance(result, list)
            assert len(result) == 1
            assert result[0]["title"] == "PLS 규정 안내"
            assert result[0]["relevance"] == 0.85

from unittest.mock import AsyncMock, MagicMock

import pytest

from services.llm_service import LLMService


@pytest.mark.asyncio
async def test_generate_sql_and_chart_success():
    service = LLMService()
    service.graph = MagicMock()

    # Mock return state
    mock_final_state = {
        "sql": "SELECT * FROM df",
        "chart_type": "BarChart",
        "explanation": "Test explanation",
        "error": None,
        "attempts": 1,
    }

    service.graph.ainvoke = AsyncMock(return_value=mock_final_state)

    response = await service.generate_sql_and_chart(
        user_query="How many rows?",
        schema_context="Table df",
        data_proc=MagicMock(),
        thread_id="test_thread",
    )

    assert response["sql"] == "SELECT * FROM df"
    assert response["chart_type"] == "BarChart"
    assert "error" not in response

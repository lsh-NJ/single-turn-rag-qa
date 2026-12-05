from httpx import AsyncClient


async def test_openapi_exposes_version_tags_and_core_routes(
    client: AsyncClient,
) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    payload = response.json()

    assert payload["info"]["title"] == "Single-turn RAG QA Backend"
    assert payload["info"]["version"] == "1.0.0"

    tags = {tag["name"] for tag in payload["tags"]}
    assert {"auth", "user", "rag"} <= tags

    paths = payload["paths"]
    assert "/rag/query" in paths
    assert "/rag/documents" in paths
    assert "/chat" not in paths
    assert "/conversations" not in paths
    assert "/structured/extract" not in paths

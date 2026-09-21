from httpx import AsyncClient


async def test_openapi_exposes_version_tags_and_core_routes(
    client: AsyncClient,
) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    payload = response.json()

    assert payload["info"]["title"] == "AI Chat Backend V2"
    assert payload["info"]["version"] == "0.20.0"

    tags = {tag["name"] for tag in payload["tags"]}
    assert {"auth", "chat", "conversations", "rag"}.issubset(tags)

    paths = payload["paths"]
    assert "/chat/stream" in paths
    assert "/rag/query" in paths
    assert "/rag/documents" in paths

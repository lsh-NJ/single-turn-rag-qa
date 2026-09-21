"""Week 17 Day 5：注册 → 上传 → worker → 查询 → 引用的垂直切片验收。"""

from app.rag.ingestion_processor import PostgresIngestionProcessor
from app.tests.fakes import DeterministicEmbedder
from app.workers.rag_ingestion_worker import RagIngestionWorker


async def test_register_upload_worker_query_vertical_slice(
    client,
    rag_upload_storage,
    llm_provider,
) -> None:
    register_response = await client.post(
        "/auth/register",
        json={"username": "vertical-user", "password": "password123"},
    )
    assert register_response.status_code == 201

    login_response = await client.post(
        "/auth/login",
        data={"username": "vertical-user", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    upload_response = await client.post(
        "/rag/documents",
        headers=headers,
        files={
            "file": (
                "refund.md",
                "# 退款政策\n\n商品支持 7 天内退款。".encode(),
                "text/markdown",
            )
        },
    )
    assert upload_response.status_code == 202
    job_id = upload_response.json()["job_id"]

    worker = RagIngestionWorker(
        processor=PostgresIngestionProcessor(
            storage=rag_upload_storage,
            embedder=DeterministicEmbedder(),
        ),
    )
    assert await worker.run_once() is True

    job_response = await client.get(
        f"/rag/documents/ingestion-jobs/{job_id}",
        headers=headers,
    )
    assert job_response.status_code == 200
    assert job_response.json()["status"] == "succeeded"

    llm_provider.complete_result = "商品支持 7 天内退款 [1]。"
    query_response = await client.post(
        "/rag/query",
        headers=headers,
        json={"question": "退款政策是什么？"},
    )

    assert query_response.status_code == 200
    body = query_response.json()
    assert body["refused"] is False
    assert body["answer"] == "商品支持 7 天内退款 [1]。"
    assert len(body["citations"]) == 1
    assert body["citations"][0]["label"] == "1"
    assert body["retrieved_chunk_ids"]

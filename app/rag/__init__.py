"""单轮混合 RAG：解析、切分、入库、检索、引用与拒答。

建议按下面两条链路阅读：

查询链路：
    api.rag.rag_query
      -> services.rag_service.RagQueryService.ask
      -> rag.composition.create_postgres_hybrid_retriever
      -> rag.hybrid.AsyncHybridRetriever.search
           -> rag.postgres_fts（稀疏分支）
           -> rag.postgres_dense（稠密分支）
           -> rag.fusion.rrf_fuse（融合）
      -> rag.context_builder.RagContextBuilder.build（编号 + token 预算）
      -> llm.contracts.LLMProvider.complete（生成）
      -> rag.citation.validate_answer_citations（引用校验）
      -> rag.refusal.RagRefusalPolicy（分层拒答）

入库链路：
    rag.ingestion_processor.PostgresIngestionProcessor.process
      -> rag.parsers.parse_document
      -> rag.chunking.chunk_document
      -> rag.ingestion.ingest_document_async（幂等 + 版本）
      -> rag.postgres_store.PostgresChunkStore.save_chunks（embedding 入库）
"""

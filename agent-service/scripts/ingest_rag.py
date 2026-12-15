"""RAG 知识库构建脚本。

流程（参考 notebooks/day09/01.rag_pipeline.ipynb，与 notebooks/03.ipynb 中的原型一致）：
1. 初始化 EmbeddingModel（SiliconFlow 的 OpenAI 兼容接口，BAAI/bge-m3）
2. 初始化 Milvus VectorStore（dense + sparse 双向量，BM25 中文分词）
3. 初始化 RAGPipeline
4. 调用 ProductService.list_products() 查询全部产品
5. 逐个产品调用 RAGPipeline.ingest()：解析条款、切分父子块，写入 Milvus + PostgreSQL

用法（需要 PostgreSQL / Milvus / MinerU 均可访问）：

    python -m scripts.ingest_rag
"""
from __future__ import annotations

import argparse
import asyncio
import os

from dotenv import load_dotenv
from langchain.embeddings import init_embeddings
from langchain_milvus import BM25BuiltInFunction, Milvus

from app.core.config import APP_ROOT, settings
from app.core.logging import configure_logging, get_logger
from app.infra.database import AsyncSessionFactory, close_database
from app.modules.product.models import Product
from app.modules.product.service import ProductService
from app.rag.pipeline import RAGPipeline

configure_logging(settings.logging.level)
logger = get_logger(__name__)

# Milvus 集合名，与检索端保持一致
COLLECTION_NAME = "insurance_collection"


def build_embeddings():
    """初始化 EmbeddingModel。"""
    # EMBED_API_KEY / EMBED_BASE_URL 只写在 .env 中，未定义在 Settings 里，这里显式加载。
    load_dotenv(APP_ROOT / ".env", override=True)
    return init_embeddings(
        model="openai:BAAI/bge-m3",
        api_key=os.getenv("EMBED_API_KEY"),
        base_url=os.getenv("EMBED_BASE_URL"),
    )


def build_vector_store(embeddings) -> Milvus:
    """初始化 Milvus VectorStore（dense + sparse 混合检索）。"""
    return Milvus(
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME,
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )


async def list_products() -> list[Product]:
    """查询全部保险产品。"""
    async with AsyncSessionFactory() as session:
        return await ProductService(session).list_products()


async def build_knowledge_base(
    force: bool = False,
    product_id: int | None = None,
) -> None:
    """构建 RAG 知识库。

    Args:
        force: 为 True 时忽略已入库产品，全部重新构建；
            否则跳过 PostgreSQL 中已有父块的产品（支持中断后续跑）。
        product_id: 只处理指定产品 id；为 None 时处理全部产品。
    """
    logger.info(f"开始构建 RAG 知识库，集合：{COLLECTION_NAME}")

    embeddings = build_embeddings()
    vector_store = build_vector_store(embeddings)
    pipeline = RAGPipeline(vector_store)

    try:
        products = await list_products()
        if product_id is not None:
            products = [product for product in products if product.id == product_id]
            logger.info(f"只处理产品 id={product_id}，匹配到 {len(products)} 个")
        total = len(products)
        logger.info(f"待处理保险产品数量：{total}")
        if total == 0:
            if product_id is not None:
                logger.warning(f"没有找到 id={product_id} 的保险产品，结束")
            else:
                logger.warning("没有查询到任何保险产品，结束")
            return

        succeeded = 0
        skipped = 0
        failed: list[tuple[int, str, str]] = []

        for index, product in enumerate(products, start=1):
            if not force and await pipeline.is_ingested(product.id):
                skipped += 1
                logger.info(f"[{index}/{total}] 已构建，跳过：{product.name}")
                continue

            logger.info(f"[{index}/{total}] 开始处理：{product.name}（{product.clause_name}）")
            try:
                await pipeline.ingest(product)
            except Exception as exc:  # 单个产品失败不影响后续产品
                failed.append((product.id, product.name, str(exc)))
                logger.exception(f"[{index}/{total}] 处理失败：{product.name}")
            else:
                succeeded += 1
                logger.info(f"[{index}/{total}] 处理完成：{product.name}")

        logger.info(
            f"知识库构建结束：成功 {succeeded} 个，跳过 {skipped} 个，失败 {len(failed)} 个"
        )
        for product_id, name, reason in failed:
            logger.warning(f"失败产品 id={product_id} name={name}：{reason}")
    finally:
        pipeline.close()
        await close_database()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="构建 RAG 知识库：解析全部保险条款并写入 Milvus + PostgreSQL"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="忽略已入库产品，强制全部重新构建",
    )
    parser.add_argument(
        "--product-id",
        type=int,
        default=None,
        help="只处理指定产品 id，例如 --product-id 9",
    )
    return parser.parse_args()


def main() -> None:
    """入口。Windows 下使用 Selector 事件循环，避免 Proactor 与 psycopg/asyncpg 的兼容问题。"""
    args = parse_args()
    asyncio.run(
        build_knowledge_base(force=args.force, product_id=args.product_id),
        loop_factory=asyncio.SelectorEventLoop,
    )


if __name__ == "__main__":
    main()

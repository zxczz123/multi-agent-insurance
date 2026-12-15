from langchain.chat_models import init_chat_model
from langchain_milvus import Milvus
from mineru import MinerU
from pymilvus import Function, FunctionType

from app.core.config import settings
from app.infra.database import AsyncSessionFactory
from app.rag.models import ParentChunk
from app.rag.repository import ParentChunkRepository


def create_cross_encoder_ranker(queries: str):
    return Function(
        name="dashscope_semantic_ranker",  # ranker名词，唯一即可
        input_field_names=["text"],  # 原始文档字段
        function_type=FunctionType.RERANK,  # ranker类型，这里是rerank
        params={
            "reranker": "model",  # rerank类型，基于模型rerank，也...
            "provider": "ali",  # rerank模型提供者
            "model_name": "gte-rerank-v2",  # rerank模型名称
            "queries": [queries],  # 查询条件
            "max_client_batch_size": 5,  # 向模型发送请求时的批处理...
        },
    )

class ParentChunksRetriever:
    def __init__(self,vector_store:Milvus):
        self._vector_store = vector_store

    async def retrieve(self,query:str,k:int,product_id:int)->list[ParentChunk]:
        childs = await self._vector_store.asimilarity_search(
            query=query,
            k=k,
            fetch_k=10,
            expr=f"product_id=={product_id}",
            reranker=create_cross_encoder_ranker(query)
        )
        parent_ids =  list(dict.fromkeys(
                child.metadata["parent_id"] for child in childs
            ))

        async with AsyncSessionFactory() as session:
            parents = await ParentChunkRepository(session).query_by_ids(parent_ids)
        if not parents:
            return None
        parent_dict ={
            str(parent.id):parent for parent in parents
        }
        parent_chunks = [
            parent_dict.get(parent_id) for parent_id in parent_ids
        ]
        return parent_chunks

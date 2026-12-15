from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import ParentChunk


class ParentChunkRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def delete_by_product_id(self, product_id: int) -> None:
        await self.session.execute(
            delete(ParentChunk).where(
                ParentChunk.product_id == product_id
            )
        )

    def add_all(self, parent_chunks: list[ParentChunk]) -> None:
        self.session.add_all(parent_chunks)

    async def exists_by_product_id(self, product_id: int) -> bool:
        """判断该产品是否已经写入过父块（用于断点续跑）。"""
        count = await self.session.scalar(
            select(func.count()).select_from(ParentChunk).where(
                ParentChunk.product_id == product_id
            )
        )
        return bool(count)

    async def query_by_ids(self, ids: list[str]) -> list[ParentChunk]:
        """按父块 id（Milvus 子块 metadata 里的字符串）批量查询父块。"""
        if not ids:
            return []
        result = await self.session.scalars(
            select(ParentChunk).where(
                ParentChunk.id.in_([UUID(str(i)) for i in ids])
            )
        )
        return list(result.all())

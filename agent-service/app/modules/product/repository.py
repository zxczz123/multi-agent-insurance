from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.modules.product.models import Product


class ProductRepository:
    def __init__(self,session:AsyncSession):
        self.session = session

    async def query_product_page(
        self,
        category:str | None=None,
        product_name:str | None=None,
        page:int=1,
        page_size:int=20,
    )->tuple[list[Product],int]:
        conditions = [Product.status=='active']
        if category:
            conditions.append(Product.category == category)
        if product_name:
            conditions.append(Product.name.ilike(f"%{product_name}%"))
        total = await self.session.scalar(
            select(func.count()).select_from(Product).where(*conditions)
        )
        result = await self.session.scalars(
            select(Product).where(*conditions).order_by(Product.id.asc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.all()), total or 0
    async def list_products(self)->list[Product]:
        """查询全部保险产品（用于构建 RAG 知识库）。"""
        result = await self.session.scalars(
            select(Product).order_by(Product.id.asc())
        )
        return list(result.all())
    async def find_by_limit(self,category:str,limit: int,premium:Decimal|None=None)->list[Product]:
        condition = [Product.status=='active',Product.category == category,]
        if premium is not None:
            condition.append(Product.min_premium<premium)
        result = await self.session.scalars(
            select(Product).where(*condition).order_by(
                Product.min_premium.asc().nullslast(),
                Product.id.asc()
            ).limit(limit)
        )
        return list(result.all())
    
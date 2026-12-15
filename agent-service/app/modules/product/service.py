from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository


class ProductService:
    def __init__(self,session:AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)
    async def query_product_page(
        self,
        category:str | None=None,
        product_name:str | None=None,
        page:int=1,
        page_size:int=20,
    )->tuple[list[Product],int]:
        return await self.repository.query_product_page(category, product_name, page, page_size)
    async def list_products(self)->list[Product]:
        """查询全部保险产品。"""
        return await self.repository.list_products()
    async def find_by_limit(self,category:list[str],limit:int,premium:Decimal|None=None)->list[Product]:
        candidates =[]
        for c in dict.fromkeys(category):
            results = await self.repository.find_by_limit(c,limit,premium)

            candidates.extend(results)
        return candidates
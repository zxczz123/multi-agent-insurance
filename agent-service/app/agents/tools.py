from decimal import Decimal


from fastapi.encoders import jsonable_encoder
from langchain_core.tools import tool

from app.infra.database import AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.service import ProductService

@tool
async def query_candidates(
        categories:list[str],
        premium:Decimal,
        limit:int = 5
):
    """
    根据险种和保费条件查询可用于推荐的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products: list[Product] = await service.find_by_limit(categories,limit,premium)
        return jsonable_encoder(products)
@tool
async def search_products(keyword: str = "") -> list[dict]:
    """按产品名称或关键词搜索保险产品，返回产品 id、名称、险种和保险公司。

    用于在回答理赔/条款问题前确认用户咨询的是哪款产品、拿到 product_id。
    keyword 为空时返回全部在售产品。
    """
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        product_name = keyword.strip() or None
        products, _ = await service.query_product_page(
            product_name=product_name, page=1, page_size=50
        )
    return [
        {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "insurer": product.insurer,
        }
        for product in products
    ]


@tool
async def retrieve_insurance_clause(query:str,product_id:int,k=5,):
    """查询指定保险产品的条款内容。

       Args:
           query: 需要从保险条款中查询的问题。
           k:返回文档的数量
           product_id: 保险产品ID。
       """
    from app.rag import retriever
    chunks = await retriever.retrieve(query,k,product_id)
    result = [
        f"section_path:{chunk.section_path}\n content:{chunk.content}"
        for chunk in chunks
    ]
    return result
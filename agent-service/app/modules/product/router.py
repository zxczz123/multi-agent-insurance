from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import PageResult
from app.infra.database import get_session
from app.modules.product.schemas import ProductResponse
from app.modules.product.service import ProductService
from decimal import Decimal
router =APIRouter(prefix="/api/v1/products",tags=["产品相关接口"])
def get_service(session:AsyncSession=Depends(get_session))->ProductService:
        return ProductService(session)
@router.get("",response_model=PageResult[ProductResponse])
async def query_product_page(
    category:str | None=None,
    product_name:str | None=None,
    page:int=1,
    page_size:int=20,
    service=Depends(get_service)
)->PageResult[ProductResponse]:
    # 2.查询，返回tuple[list[Product], int]
    products, total = await service.query_product_page(category, product_name, page, page_size)
    # 3.封装结果返回
    return PageResult(
        items=products,  # list[Product]
        page=page,
        page_size=page_size,
        total=total
    )
@router.get("/candidates",response_model=list[ProductResponse])
async def find_by_limit( category: list[str],
    limit: int =5,
    premium: Decimal | None = None,
    service = Depends(get_service))->list[ProductResponse]:
    return await service.find_by_limit(category,limit,premium)
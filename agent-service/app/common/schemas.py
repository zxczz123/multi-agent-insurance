from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    """通用分页响应结构"""

    items: list[T]
    page: int
    page_size: int
    total: int
class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
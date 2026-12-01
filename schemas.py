from typing import Optional
from pydantic import BaseModel, ConfigDict


class ItemIn(BaseModel):
    name: str
    description: Optional[str] = None


class Item(ItemIn):
    model_config = ConfigDict(from_attributes=True)
    id: int

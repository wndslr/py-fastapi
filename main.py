from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Query
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database import init_db, get_db
from models import ItemModel
from schemas import Item, ItemIn, ItemPatch, ItemCount


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="CRUD Service",
    swagger_ui_parameters={"defaultModelsExpandDepth": -1},
    lifespan=lifespan,
)


@app.get("/items", response_model=list[Item])
async def list_items(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ItemModel))
    return result.scalars().all()


@app.get("/items/count", response_model=ItemCount)
async def count_items(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(func.count()).select_from(ItemModel))
    return {"count": result.scalar_one()}


@app.get("/items/search", response_model=list[Item])
async def search_items(q: str = Query(..., min_length=1), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ItemModel).where(ItemModel.name.ilike(f"%{q}%")))
    return result.scalars().all()


@app.get("/items/{item_id}", response_model=Item)
async def get_item(item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(ItemModel, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@app.post("/items", response_model=Item, status_code=201)
async def create_item(item: ItemIn, db: AsyncSession = Depends(get_db)):
    new_item = ItemModel(**item.model_dump())
    db.add(new_item)
    await db.commit()
    await db.refresh(new_item)
    return new_item


@app.put("/items/{item_id}", response_model=Item)
async def update_item(item_id: int, item: ItemIn, db: AsyncSession = Depends(get_db)):
    existing = await db.get(ItemModel, item_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Item not found")
    for key, value in item.model_dump().items():
        setattr(existing, key, value)
    await db.commit()
    await db.refresh(existing)
    return existing


@app.patch("/items/{item_id}", response_model=Item)
async def patch_item(item_id: int, item: ItemPatch, db: AsyncSession = Depends(get_db)):
    existing = await db.get(ItemModel, item_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Item not found")
    for key, value in item.model_dump(exclude_unset=True).items():
        setattr(existing, key, value)
    await db.commit()
    await db.refresh(existing)
    return existing


@app.delete("/items/{item_id}", status_code=204)
async def delete_item(item_id: int, db: AsyncSession = Depends(get_db)):
    existing = await db.get(ItemModel, item_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Item not found")
    await db.delete(existing)
    await db.commit()
    return None


@app.delete("/items", status_code=204)
async def delete_all_items(db: AsyncSession = Depends(get_db)):
    await db.execute(delete(ItemModel))
    await db.commit()
    return None


@app.get("/")
def health():
    return {"status": "ok"}

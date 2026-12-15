import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from database import Base, get_db
import main

TEST_DATABASE_URL = "sqlite+aiosqlite://"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        yield session


main.app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(autouse=True)
async def _setup_db():
    """Create a fresh schema before each test and drop it after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# 1. GET /  (health)
@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


# 2. POST /items (create)
@pytest.mark.asyncio
async def test_create_item(client):
    resp = await client.post("/items", json={"name": "Apple", "description": "Fruit"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Apple"
    assert data["description"] == "Fruit"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_item_requires_name(client):
    resp = await client.post("/items", json={"description": "no name"})
    assert resp.status_code == 422


# 3. GET /items (list)
@pytest.mark.asyncio
async def test_list_items_empty(client):
    resp = await client.get("/items")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_items_after_create(client):
    await client.post("/items", json={"name": "Apple"})
    await client.post("/items", json={"name": "Banana"})
    resp = await client.get("/items")
    assert resp.status_code == 200
    names = {item["name"] for item in resp.json()}
    assert names == {"Apple", "Banana"}


# 4. GET /items/{item_id} (get one)
@pytest.mark.asyncio
async def test_get_item(client):
    created = (await client.post("/items", json={"name": "Apple"})).json()
    resp = await client.get(f"/items/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Apple"


@pytest.mark.asyncio
async def test_get_item_not_found(client):
    resp = await client.get("/items/999")
    assert resp.status_code == 404


# 5. PUT /items/{item_id} (full update)
@pytest.mark.asyncio
async def test_update_item(client):
    created = (
        await client.post("/items", json={"name": "Apple", "description": "Fruit"})
    ).json()
    resp = await client.put(
        f"/items/{created['id']}", json={"name": "Green Apple", "description": None}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Green Apple"
    assert data["description"] is None


@pytest.mark.asyncio
async def test_update_item_not_found(client):
    resp = await client.put("/items/999", json={"name": "Ghost"})
    assert resp.status_code == 404


# 6. PATCH /items/{item_id} (partial update)
@pytest.mark.asyncio
async def test_patch_item_partial(client):
    created = (
        await client.post("/items", json={"name": "Apple", "description": "Fruit"})
    ).json()
    resp = await client.patch(
        f"/items/{created['id']}", json={"description": "Tasty fruit"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Apple"
    assert data["description"] == "Tasty fruit"


@pytest.mark.asyncio
async def test_patch_item_not_found(client):
    resp = await client.patch("/items/999", json={"name": "Ghost"})
    assert resp.status_code == 404


# 7. DELETE /items/{item_id} (delete one)
@pytest.mark.asyncio
async def test_delete_item(client):
    created = (await client.post("/items", json={"name": "Apple"})).json()
    resp = await client.delete(f"/items/{created['id']}")
    assert resp.status_code == 204
    resp = await client.get(f"/items/{created['id']}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_item_not_found(client):
    resp = await client.delete("/items/999")
    assert resp.status_code == 404


# 8. DELETE /items (delete all)
@pytest.mark.asyncio
async def test_delete_all_items(client):
    await client.post("/items", json={"name": "Apple"})
    await client.post("/items", json={"name": "Banana"})
    resp = await client.delete("/items")
    assert resp.status_code == 204
    resp = await client.get("/items")
    assert resp.json() == []


# 9. GET /items/count
@pytest.mark.asyncio
async def test_count_items(client):
    resp = await client.get("/items/count")
    assert resp.status_code == 200
    assert resp.json() == {"count": 0}

    await client.post("/items", json={"name": "Apple"})
    await client.post("/items", json={"name": "Banana"})
    resp = await client.get("/items/count")
    assert resp.json() == {"count": 2}


# 10. GET /items/search
@pytest.mark.asyncio
async def test_search_items(client):
    await client.post("/items", json={"name": "Green Apple"})
    await client.post("/items", json={"name": "Banana"})
    await client.post("/items", json={"name": "Red Apple"})

    resp = await client.get("/items/search", params={"q": "apple"})
    assert resp.status_code == 200
    names = {item["name"] for item in resp.json()}
    assert names == {"Green Apple", "Red Apple"}


@pytest.mark.asyncio
async def test_search_items_requires_query(client):
    resp = await client.get("/items/search")
    assert resp.status_code == 422


# Проверка на работу с БД, а не с памятью
@pytest.mark.asyncio
async def test_data_persists_across_requests(client):
    created = (await client.post("/items", json={"name": "Persistent"})).json()
    resp = await client.get(f"/items/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Persistent"

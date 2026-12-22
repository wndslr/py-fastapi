import allure
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from database import Base, get_db
import main

pytestmark = allure.feature("Items API")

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
@allure.story("Health check")
@allure.title("GET / возвращает статус ok")
@pytest.mark.asyncio
async def test_health(client):
    with allure.step("Запрашиваем корневой эндпоинт"):
        resp = await client.get("/")
    with allure.step("Проверяем статус и тело ответа"):
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


# 2. POST /items (create)
@allure.story("Создание item")
@allure.title("POST /items создаёт запись с именем и описанием")
@pytest.mark.asyncio
async def test_create_item(client):
    with allure.step("Создаём item"):
        resp = await client.post("/items", json={"name": "Apple", "description": "Fruit"})
    with allure.step("Проверяем ответ"):
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Apple"
        assert data["description"] == "Fruit"
        assert "id" in data


@allure.story("Создание item")
@allure.title("POST /items без имени возвращает 422")
@pytest.mark.asyncio
async def test_create_item_requires_name(client):
    with allure.step("Отправляем запрос без обязательного поля name"):
        resp = await client.post("/items", json={"description": "no name"})
    with allure.step("Проверяем, что валидация отклонила запрос"):
        assert resp.status_code == 422


# 3. GET /items (list)
@allure.story("Список items")
@allure.title("GET /items на пустой БД возвращает пустой список")
@pytest.mark.asyncio
async def test_list_items_empty(client):
    resp = await client.get("/items")
    assert resp.status_code == 200
    assert resp.json() == []


@allure.story("Список items")
@allure.title("GET /items возвращает все созданные записи")
@pytest.mark.asyncio
async def test_list_items_after_create(client):
    with allure.step("Создаём два item"):
        await client.post("/items", json={"name": "Apple"})
        await client.post("/items", json={"name": "Banana"})
    with allure.step("Запрашиваем список и проверяем содержимое"):
        resp = await client.get("/items")
        assert resp.status_code == 200
        names = {item["name"] for item in resp.json()}
        assert names == {"Apple", "Banana"}


# 4. GET /items/{item_id} (get one)
@allure.story("Получение item по id")
@allure.title("GET /items/{id} возвращает существующий item")
@pytest.mark.asyncio
async def test_get_item(client):
    created = (await client.post("/items", json={"name": "Apple"})).json()
    resp = await client.get(f"/items/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Apple"


@allure.story("Получение item по id")
@allure.title("GET /items/{id} для несуществующего id возвращает 404")
@pytest.mark.asyncio
async def test_get_item_not_found(client):
    resp = await client.get("/items/999")
    assert resp.status_code == 404


# 5. PUT /items/{item_id} (full update)
@allure.story("Обновление item (PUT)")
@allure.title("PUT /items/{id} полностью обновляет запись")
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


@allure.story("Обновление item (PUT)")
@allure.title("PUT /items/{id} для несуществующего id возвращает 404")
@pytest.mark.asyncio
async def test_update_item_not_found(client):
    resp = await client.put("/items/999", json={"name": "Ghost"})
    assert resp.status_code == 404


# 6. PATCH /items/{item_id} (partial update)
@allure.story("Частичное обновление item (PATCH)")
@allure.title("PATCH /items/{id} обновляет только переданные поля")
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


@allure.story("Частичное обновление item (PATCH)")
@allure.title("PATCH /items/{id} для несуществующего id возвращает 404")
@pytest.mark.asyncio
async def test_patch_item_not_found(client):
    resp = await client.patch("/items/999", json={"name": "Ghost"})
    assert resp.status_code == 404


# 7. DELETE /items/{item_id} (delete one)
@allure.story("Удаление одного item")
@allure.title("DELETE /items/{id} удаляет запись")
@pytest.mark.asyncio
async def test_delete_item(client):
    created = (await client.post("/items", json={"name": "Apple"})).json()
    resp = await client.delete(f"/items/{created['id']}")
    assert resp.status_code == 204
    resp = await client.get(f"/items/{created['id']}")
    assert resp.status_code == 404


@allure.story("Удаление одного item")
@allure.title("DELETE /items/{id} для несуществующего id возвращает 404")
@pytest.mark.asyncio
async def test_delete_item_not_found(client):
    resp = await client.delete("/items/999")
    assert resp.status_code == 404


# 8. DELETE /items (delete all)
@allure.story("Удаление всех items")
@allure.title("DELETE /items удаляет все записи")
@pytest.mark.asyncio
async def test_delete_all_items(client):
    await client.post("/items", json={"name": "Apple"})
    await client.post("/items", json={"name": "Banana"})
    resp = await client.delete("/items")
    assert resp.status_code == 204
    resp = await client.get("/items")
    assert resp.json() == []


# 9. GET /items/count
@allure.story("Подсчёт items")
@allure.title("GET /items/count возвращает актуальное количество")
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
@allure.story("Поиск items")
@allure.title("GET /items/search находит совпадения без учёта регистра")
@pytest.mark.asyncio
async def test_search_items(client):
    with allure.step("Создаём три item"):
        await client.post("/items", json={"name": "Green Apple"})
        await client.post("/items", json={"name": "Banana"})
        await client.post("/items", json={"name": "Red Apple"})

    with allure.step("Ищем по подстроке 'apple'"):
        resp = await client.get("/items/search", params={"q": "apple"})
        assert resp.status_code == 200
        names = {item["name"] for item in resp.json()}
        assert names == {"Green Apple", "Red Apple"}


@allure.story("Поиск items")
@allure.title("GET /items/search без параметра q возвращает 422")
@pytest.mark.asyncio
async def test_search_items_requires_query(client):
    resp = await client.get("/items/search")
    assert resp.status_code == 422


# Проверка на работу с БД, а не с памятью
@allure.story("Персистентность данных")
@allure.title("Данные сохраняются в БД между запросами")
@pytest.mark.asyncio
async def test_data_persists_across_requests(client):
    created = (await client.post("/items", json={"name": "Persistent"})).json()
    resp = await client.get(f"/items/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Persistent"

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from custom_components.farmaciola.storage import (
    FarmaciolaStorage,
    NotFoundError,
    StorageError,
)


@pytest.fixture
def mock_hass():
    return MagicMock()


@pytest.fixture
async def storage(mock_hass):
    with patch("custom_components.farmaciola.storage.Store") as MockStore:
        mock_store = AsyncMock()
        mock_store.async_load.return_value = {}
        MockStore.return_value = mock_store
        s = FarmaciolaStorage(mock_hass)
        await s.async_load()
        yield s, mock_store


@pytest.fixture
async def storage_only(mock_hass):
    with patch("custom_components.farmaciola.storage.Store") as MockStore:
        mock_store = AsyncMock()
        mock_store.async_load.return_value = {}
        MockStore.return_value = mock_store
        s = FarmaciolaStorage(mock_hass)
        await s.async_load()
        yield s


async def test_add_medicine_returns_uuid(storage):
    s, mock_store = storage
    med_id = await s.add_medicine({"source": "cima", "nombre": "Ibuprofeno 600mg"})
    assert len(med_id) == 36
    assert "-" in med_id
    mock_store.async_save.assert_called()


async def test_add_medicine_stores_data(storage):
    s, mock_store = storage
    med_id = await s.add_medicine({"source": "cima", "nombre": "Paracetamol"})
    result = s.get_by_id(med_id)
    assert result["nombre"] == "Paracetamol"
    assert result["id"] == med_id
    assert result["notified_at"] is None
    assert "created_at" in result
    mock_store.async_save.assert_called()


async def test_get_all_returns_list(storage_only):
    await storage_only.add_medicine({"nombre": "A"})
    await storage_only.add_medicine({"nombre": "B"})
    all_meds = storage_only.get_all()
    assert len(all_meds) == 2


async def test_update_medicine(storage):
    s, mock_store = storage
    med_id = await s.add_medicine({"nombre": "Old"})
    original_created_at = s.get_by_id(med_id)["created_at"]
    mock_store.async_save.reset_mock()
    success = await s.update_medicine(med_id, {"nombre": "New"})
    assert success is True
    assert s.get_by_id(med_id)["nombre"] == "New"
    assert s.get_by_id(med_id)["created_at"] == original_created_at
    mock_store.async_save.assert_called()


async def test_update_medicine_not_found(storage_only):
    success = await storage_only.update_medicine("nonexistent-id", {"nombre": "X"})
    assert success is False


async def test_delete_medicine(storage):
    s, mock_store = storage
    med_id = await s.add_medicine({"nombre": "ToDelete"})
    mock_store.async_save.reset_mock()
    success = await s.delete_medicine(med_id)
    assert success is True
    assert s.get_by_id(med_id) is None
    mock_store.async_save.assert_called()


async def test_delete_medicine_not_found(storage_only):
    success = await storage_only.delete_medicine("nonexistent-id")
    assert success is False


async def test_mark_notified(storage):
    s, mock_store = storage
    med_id = await s.add_medicine({"nombre": "Expiring"})
    mock_store.async_save.reset_mock()
    await s.mark_notified(med_id)
    assert s.get_by_id(med_id)["notified_at"] is not None
    mock_store.async_save.assert_called()


async def test_mark_notified_twice_succeeds(storage):
    s, mock_store = storage
    med_id = await s.add_medicine({"nombre": "Expiring"})
    mock_store.async_save.reset_mock()
    await s.mark_notified(med_id)
    first_notified_at = s.get_by_id(med_id)["notified_at"]
    assert first_notified_at is not None

    await s.mark_notified(med_id)
    second_notified_at = s.get_by_id(med_id)["notified_at"]
    assert second_notified_at is not None
    assert mock_store.async_save.call_count == 2


async def test_get_list_excludes_foto_manual(storage_only):
    await storage_only.add_medicine({"nombre": "A", "foto_manual": "base64data"})
    await storage_only.add_medicine({"nombre": "B"})
    result = storage_only.get_list()
    assert len(result) == 2
    for item in result:
        assert "foto_manual" not in item
        assert "has_foto_manual" in item
    with_foto = next(r for r in result if r["nombre"] == "A")
    without_foto = next(r for r in result if r["nombre"] == "B")
    assert with_foto["has_foto_manual"] is True
    assert without_foto["has_foto_manual"] is False


async def test_mark_notified_nonexistent_is_noop(storage_only):
    await storage_only.mark_notified("nonexistent-id")


# --- Cabinets / multi-farmaciola ---


async def _load(raw, language="ca"):
    hass = MagicMock()
    hass.config.language = language
    with patch("custom_components.farmaciola.storage.Store") as MockStore:
        mock_store = AsyncMock()
        mock_store.async_load.return_value = raw
        MockStore.return_value = mock_store
        s = FarmaciolaStorage(hass)
        await s.async_load()
    return s, mock_store


async def test_fresh_install_creates_default_cabinet():
    s, mock_store = await _load(None, "ca")
    cabinets = s.get_cabinets()
    assert len(cabinets) == 1
    assert cabinets[0]["name"] == "Farmaciola"
    mock_store.async_save.assert_called()


async def test_default_cabinet_name_english():
    s, _ = await _load(None, "en")
    assert s.get_cabinets()[0]["name"] == "Medicine cabinet"


async def test_legacy_flat_data_migrated_to_default_cabinet():
    legacy = {
        "m1": {"id": "m1", "nombre": "A", "notified_at": "2024-01-01T00:00:00Z"},
        "m2": {"id": "m2", "nombre": "B", "notified_at": None},
    }
    s, mock_store = await _load(legacy, "es")
    cabinet = s.get_cabinets()[0]
    assert cabinet["name"] == "Farmaciola"
    assert {m["id"] for m in s.get_all(cabinet["id"])} == {"m1", "m2"}
    assert s.get_by_id("m1")["notified_at"] == "2024-01-01T00:00:00Z"
    saved = mock_store.async_save.call_args[0][0]
    assert set(saved) == {"cabinets", "medicines"}


async def test_new_layout_loaded_untouched():
    raw = {
        "cabinets": {
            "c1": {
                "id": "c1",
                "name": "Kitchen",
                "icon": "mdi:pill",
                "description": "",
                "area_id": None,
                "order": 0,
                "created_at": "2024-01-01",
                "updated_at": "2024-01-01",
            }
        },
        "medicines": {"m1": {"id": "m1", "cabinet_id": "c1", "nombre": "A"}},
    }
    s, mock_store = await _load(raw)
    assert [c["id"] for c in s.get_cabinets()] == ["c1"]
    mock_store.async_save.assert_not_called()


async def test_add_cabinet_validates_and_orders(storage_only):
    first = storage_only.get_cabinets()[0]
    cid = await storage_only.add_cabinet(
        {"name": "  Beach house ", "icon": "mdi:home", "description": "Upstairs"}
    )
    cab = storage_only.get_cabinet(cid)
    assert cab["name"] == "Beach house"
    assert cab["order"] == first["order"] + 1
    assert storage_only.get_cabinets()[-1]["id"] == cid


async def test_add_cabinet_rejects_bad_input(storage_only):
    with pytest.raises(StorageError):
        await storage_only.add_cabinet({"name": "  "})
    with pytest.raises(StorageError):
        await storage_only.add_cabinet({"name": "x" * 100})
    with pytest.raises(StorageError):
        await storage_only.add_cabinet({"name": "ok", "icon": "pill"})


async def test_update_cabinet_partial(storage_only):
    cid = await storage_only.add_cabinet({"name": "A", "description": "d"})
    assert await storage_only.update_cabinet(cid, {"name": "B"}) is True
    cab = storage_only.get_cabinet(cid)
    assert cab["name"] == "B" and cab["description"] == "d"
    assert await storage_only.update_cabinet("nope", {"name": "X"}) is False


async def test_reorder_cabinets(storage_only):
    a = storage_only.get_cabinets()[0]["id"]
    b = await storage_only.add_cabinet({"name": "B"})
    await storage_only.reorder_cabinets([b, a])
    assert [c["id"] for c in storage_only.get_cabinets()] == [b, a]
    with pytest.raises(StorageError):
        await storage_only.reorder_cabinets([a])


async def test_add_medicine_to_cabinet_and_filter(storage_only):
    a = storage_only.get_cabinets()[0]["id"]
    b = await storage_only.add_cabinet({"name": "B"})
    m1 = await storage_only.add_medicine({"nombre": "X"}, cabinet_id=a)
    m2 = await storage_only.add_medicine({"nombre": "Y"}, cabinet_id=b)
    assert [m["id"] for m in storage_only.get_list(a)] == [m1]
    assert [m["id"] for m in storage_only.get_list(b)] == [m2]
    assert len(storage_only.get_list()) == 2


async def test_add_medicine_defaults_to_first_cabinet(storage_only):
    mid = await storage_only.add_medicine({"nombre": "X"})
    assert (
        storage_only.get_by_id(mid)["cabinet_id"]
        == storage_only.get_cabinets()[0]["id"]
    )


async def test_add_medicine_unknown_cabinet_raises(storage_only):
    with pytest.raises(NotFoundError):
        await storage_only.add_medicine({"nombre": "X"}, cabinet_id="nope")


async def test_move_medicine_between_cabinets_keeps_notified(storage_only):
    a = storage_only.get_cabinets()[0]["id"]
    b = await storage_only.add_cabinet({"name": "B"})
    mid = await storage_only.add_medicine({"nombre": "X"}, cabinet_id=a)
    await storage_only.mark_notified(mid)
    notified = storage_only.get_by_id(mid)["notified_at"]
    assert await storage_only.update_medicine(mid, {"cabinet_id": b}) is True
    med = storage_only.get_by_id(mid)
    assert med["cabinet_id"] == b and med["notified_at"] == notified
    with pytest.raises(NotFoundError):
        await storage_only.update_medicine(mid, {"cabinet_id": "nope"})


async def test_delete_cabinet_moves_medicines(storage_only):
    a = storage_only.get_cabinets()[0]["id"]
    b = await storage_only.add_cabinet({"name": "B"})
    mid = await storage_only.add_medicine({"nombre": "X"}, cabinet_id=b)
    await storage_only.delete_cabinet(b, move_to=a)
    assert storage_only.get_cabinet(b) is None
    assert storage_only.get_by_id(mid)["cabinet_id"] == a


async def test_delete_cabinet_deletes_medicines(storage_only):
    b = await storage_only.add_cabinet({"name": "B"})
    mid = await storage_only.add_medicine({"nombre": "X"}, cabinet_id=b)
    await storage_only.delete_cabinet(b)
    assert storage_only.get_by_id(mid) is None


async def test_delete_last_cabinet_rejected(storage_only):
    only = storage_only.get_cabinets()[0]["id"]
    with pytest.raises(StorageError):
        await storage_only.delete_cabinet(only)


async def test_delete_cabinet_invalid_move_to(storage_only):
    a = storage_only.get_cabinets()[0]["id"]
    b = await storage_only.add_cabinet({"name": "B"})
    with pytest.raises(StorageError):
        await storage_only.delete_cabinet(b, move_to=b)
    with pytest.raises(StorageError):
        await storage_only.delete_cabinet(b, move_to="nope")
    with pytest.raises(NotFoundError):
        await storage_only.delete_cabinet("nope", move_to=a)

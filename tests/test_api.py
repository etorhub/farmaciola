from unittest.mock import AsyncMock, MagicMock

from custom_components.farmaciola.api import (
    CabinetMedicinesView,
    CabinetsOrderView,
    CabinetsView,
    CabinetView,
    CimaDetailView,
    CimaSearchView,
    MedicineView,
    MedicinesView,
    NotificationSettingsView,
)
from custom_components.farmaciola.const import DEFAULT_NOTIFICATION_SETTINGS, DOMAIN
from custom_components.farmaciola.storage import NotFoundError, StorageError


def make_request(
    storage=None,
    cima=None,
    notification_settings=None,
    query_params=None,
    notify_services=None,
):
    request = MagicMock()
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    hass.services.async_services.return_value = {
        "notify": notify_services if notify_services is not None else {"notify": {}}
    }
    request.app = {"hass": hass}
    if storage is not None:
        hass.data[DOMAIN]["storage"] = storage
    if cima is not None:
        hass.data[DOMAIN]["cima"] = cima
    if notification_settings is not None:
        hass.data[DOMAIN]["notification_settings"] = notification_settings
    request.query = query_params or {}
    return request


# Call view methods as unbound functions with a MagicMock self, because the
# view classes inherit from a mocked HomeAssistantView, which breaks normal
# instance attribute resolution for methods defined in the subclass.


# --- MedicinesView ---


async def test_medicines_get_returns_list():
    storage = MagicMock()
    storage.get_list.return_value = [{"id": "1", "nombre": "Aspirina"}]
    request = make_request(storage=storage)
    self = MagicMock()

    await MedicinesView.get(self, request)

    storage.get_list.assert_called_once()
    self.json.assert_called_once_with([{"id": "1", "nombre": "Aspirina"}])


async def test_medicines_view_has_no_post():
    assert not hasattr(MedicinesView, "post")


# --- CabinetMedicinesView ---


async def test_cabinet_medicines_post_valid_json():
    storage = MagicMock()
    storage.add_medicine = AsyncMock(return_value="new-id")
    storage.get_by_id.return_value = {"id": "new-id", "nombre": "Test"}
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"nombre": "Test"})
    self = MagicMock()

    await CabinetMedicinesView.post(self, request, "cab-1")

    storage.add_medicine.assert_awaited_once_with(
        {"nombre": "Test"}, cabinet_id="cab-1"
    )
    self.json.assert_called_once_with(
        {"id": "new-id", "nombre": "Test"}, status_code=201
    )


async def test_cabinet_medicines_post_invalid_json():
    storage = MagicMock()
    request = make_request(storage=storage)
    request.json = AsyncMock(side_effect=Exception("bad json"))
    self = MagicMock()

    await CabinetMedicinesView.post(self, request, "cab-1")

    self.json.assert_called_once_with({"error": "Invalid JSON"}, status_code=400)


async def test_cabinet_medicines_post_unknown_cabinet_404():
    storage = MagicMock()
    storage.add_medicine = AsyncMock(side_effect=NotFoundError("Cabinet not found"))
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"nombre": "X"})
    self = MagicMock()

    await CabinetMedicinesView.post(self, request, "nope")

    self.json.assert_called_once_with({"error": "Cabinet not found"}, status_code=404)


async def test_cabinet_medicines_get_lists_cabinet():
    storage = MagicMock()
    storage.get_cabinet.return_value = {"id": "c"}
    storage.get_list.return_value = [{"id": "1"}]
    request = make_request(storage=storage)
    self = MagicMock()

    await CabinetMedicinesView.get(self, request, "c")

    storage.get_list.assert_called_once_with("c")
    self.json.assert_called_once_with([{"id": "1"}])


async def test_cabinet_medicines_get_unknown_404():
    storage = MagicMock()
    storage.get_cabinet.return_value = None
    request = make_request(storage=storage)
    self = MagicMock()

    await CabinetMedicinesView.get(self, request, "nope")

    self.json.assert_called_once_with({"error": "Not found"}, status_code=404)


# --- Cabinets ---


async def test_cabinets_get():
    storage = MagicMock()
    storage.get_cabinets.return_value = [{"id": "c", "name": "Kitchen"}]
    request = make_request(storage=storage)
    self = MagicMock()

    await CabinetsView.get(self, request)

    self.json.assert_called_once_with([{"id": "c", "name": "Kitchen"}])


async def test_cabinets_post_created():
    storage = MagicMock()
    storage.add_cabinet = AsyncMock(return_value="c")
    storage.get_cabinet.return_value = {"id": "c", "name": "Kitchen"}
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"name": "Kitchen"})
    self = MagicMock()

    await CabinetsView.post(self, request)

    self.json.assert_called_once_with({"id": "c", "name": "Kitchen"}, status_code=201)


async def test_cabinets_post_validation_error_400():
    storage = MagicMock()
    storage.add_cabinet = AsyncMock(
        side_effect=StorageError("Cabinet name is required")
    )
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={})
    self = MagicMock()

    await CabinetsView.post(self, request)

    self.json.assert_called_once_with(
        {"error": "Cabinet name is required"}, status_code=400
    )


async def test_cabinets_post_non_object_body_400():
    request = make_request(storage=MagicMock())
    request.json = AsyncMock(return_value=["x"])
    self = MagicMock()

    await CabinetsView.post(self, request)

    self.json.assert_called_once_with({"error": "Invalid JSON"}, status_code=400)


async def test_cabinet_put_not_found():
    storage = MagicMock()
    storage.update_cabinet = AsyncMock(return_value=False)
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"name": "X"})
    self = MagicMock()

    await CabinetView.put(self, request, "nope")

    self.json.assert_called_once_with({"error": "Not found"}, status_code=404)


async def test_cabinet_put_ok():
    storage = MagicMock()
    storage.update_cabinet = AsyncMock(return_value=True)
    storage.get_cabinet.return_value = {"id": "c", "name": "X"}
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"name": "X"})
    self = MagicMock()

    await CabinetView.put(self, request, "c")

    self.json.assert_called_once_with({"id": "c", "name": "X"})


async def test_cabinet_delete_with_move_to():
    storage = MagicMock()
    storage.delete_cabinet = AsyncMock()
    request = make_request(storage=storage, query_params={"move_to": "other"})
    self = MagicMock()

    await CabinetView.delete(self, request, "c")

    storage.delete_cabinet.assert_awaited_once_with("c", move_to="other")
    self.json.assert_called_once_with({"ok": True})


async def test_cabinet_delete_without_move_to():
    storage = MagicMock()
    storage.delete_cabinet = AsyncMock()
    request = make_request(storage=storage)
    self = MagicMock()

    await CabinetView.delete(self, request, "c")

    storage.delete_cabinet.assert_awaited_once_with("c", move_to=None)


async def test_cabinet_delete_last_cabinet_400():
    storage = MagicMock()
    storage.delete_cabinet = AsyncMock(
        side_effect=StorageError("Cannot delete the last cabinet")
    )
    request = make_request(storage=storage)
    self = MagicMock()

    await CabinetView.delete(self, request, "c")

    self.json.assert_called_once_with(
        {"error": "Cannot delete the last cabinet"}, status_code=400
    )


async def test_cabinet_delete_unknown_404():
    storage = MagicMock()
    storage.delete_cabinet = AsyncMock(side_effect=NotFoundError("Cabinet not found"))
    request = make_request(storage=storage)
    self = MagicMock()

    await CabinetView.delete(self, request, "nope")

    self.json.assert_called_once_with({"error": "Cabinet not found"}, status_code=404)


async def test_cabinets_order_put():
    storage = MagicMock()
    storage.reorder_cabinets = AsyncMock()
    storage.get_cabinets.return_value = [{"id": "b"}, {"id": "a"}]
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"ids": ["b", "a"]})
    self = MagicMock()

    await CabinetsOrderView.put(self, request)

    storage.reorder_cabinets.assert_awaited_once_with(["b", "a"])
    self.json.assert_called_once_with([{"id": "b"}, {"id": "a"}])


async def test_cabinets_order_put_invalid_400():
    storage = MagicMock()
    storage.reorder_cabinets = AsyncMock(side_effect=StorageError("bad ids"))
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"ids": ["a"]})
    self = MagicMock()

    await CabinetsOrderView.put(self, request)

    self.json.assert_called_once_with({"error": "bad ids"}, status_code=400)


async def test_medicine_put_move_to_unknown_cabinet_404():
    storage = MagicMock()
    storage.update_medicine = AsyncMock(side_effect=NotFoundError("Cabinet not found"))
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"cabinet_id": "nope"})
    self = MagicMock()

    await MedicineView.put(self, request, "m1")

    self.json.assert_called_once_with({"error": "Cabinet not found"}, status_code=404)


# --- MedicineView ---


async def test_medicine_get_found():
    storage = MagicMock()
    storage.get_by_id.return_value = {"id": "abc", "nombre": "Ibuprofeno"}
    request = make_request(storage=storage)
    self = MagicMock()

    await MedicineView.get(self, request, "abc")

    self.json.assert_called_once_with({"id": "abc", "nombre": "Ibuprofeno"})


async def test_medicine_get_not_found():
    storage = MagicMock()
    storage.get_by_id.return_value = None
    request = make_request(storage=storage)
    self = MagicMock()

    await MedicineView.get(self, request, "missing")

    self.json.assert_called_once_with({"error": "Not found"}, status_code=404)


async def test_medicine_put_success():
    storage = MagicMock()
    storage.update_medicine = AsyncMock(return_value=True)
    storage.get_by_id.return_value = {"id": "abc", "nombre": "Updated"}
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"nombre": "Updated"})
    self = MagicMock()

    await MedicineView.put(self, request, "abc")

    storage.update_medicine.assert_awaited_once_with("abc", {"nombre": "Updated"})
    self.json.assert_called_once_with({"id": "abc", "nombre": "Updated"})


async def test_medicine_put_not_found():
    storage = MagicMock()
    storage.update_medicine = AsyncMock(return_value=False)
    request = make_request(storage=storage)
    request.json = AsyncMock(return_value={"nombre": "X"})
    self = MagicMock()

    await MedicineView.put(self, request, "missing")

    self.json.assert_called_once_with({"error": "Not found"}, status_code=404)


async def test_medicine_put_invalid_json():
    storage = MagicMock()
    request = make_request(storage=storage)
    request.json = AsyncMock(side_effect=Exception("bad json"))
    self = MagicMock()

    await MedicineView.put(self, request, "abc")

    self.json.assert_called_once_with({"error": "Invalid JSON"}, status_code=400)


async def test_medicine_delete_success():
    storage = MagicMock()
    storage.delete_medicine = AsyncMock(return_value=True)
    request = make_request(storage=storage)
    self = MagicMock()

    await MedicineView.delete(self, request, "abc")

    storage.delete_medicine.assert_awaited_once_with("abc")
    self.json.assert_called_once_with({"ok": True})


async def test_medicine_delete_not_found():
    storage = MagicMock()
    storage.delete_medicine = AsyncMock(return_value=False)
    request = make_request(storage=storage)
    self = MagicMock()

    await MedicineView.delete(self, request, "missing")

    self.json.assert_called_once_with({"error": "Not found"}, status_code=404)


# --- CimaSearchView ---


async def test_cima_search_empty_query_returns_empty_list():
    cima = MagicMock()
    request = make_request(cima=cima, query_params={"q": ""})
    self = MagicMock()

    await CimaSearchView.get(self, request)

    self.json.assert_called_once_with([])
    cima.search.assert_not_called()


async def test_cima_search_no_q_param_returns_empty_list():
    cima = MagicMock()
    request = make_request(cima=cima, query_params={})
    self = MagicMock()

    await CimaSearchView.get(self, request)

    self.json.assert_called_once_with([])


async def test_cima_search_with_query_returns_results():
    cima = MagicMock()
    cima.search = AsyncMock(return_value=[{"nregistro": "123", "nombre": "Med"}])
    request = make_request(cima=cima, query_params={"q": "ibuprofeno"})
    self = MagicMock()

    await CimaSearchView.get(self, request)

    cima.search.assert_awaited_once_with("ibuprofeno")
    self.json.assert_called_once_with([{"nregistro": "123", "nombre": "Med"}])


async def test_cima_search_upstream_error_returns_502():
    cima = MagicMock()
    cima.search = AsyncMock(side_effect=Exception("CIMA down"))
    request = make_request(cima=cima, query_params={"q": "algo"})
    self = MagicMock()

    await CimaSearchView.get(self, request)

    self.json.assert_called_once_with([], status_code=502)


# --- CimaDetailView ---


async def test_cima_detail_missing_nregistro_returns_400():
    cima = MagicMock()
    request = make_request(cima=cima, query_params={})
    self = MagicMock()

    await CimaDetailView.get(self, request)

    self.json.assert_called_once_with({"error": "nregistro required"}, status_code=400)


async def test_cima_detail_returns_detail():
    cima = MagicMock()
    cima.get_detail = AsyncMock(return_value={"nregistro": "80298", "nombre": "Ibu"})
    request = make_request(cima=cima, query_params={"nregistro": "80298"})
    self = MagicMock()

    await CimaDetailView.get(self, request)

    cima.get_detail.assert_awaited_once_with("80298")
    self.json.assert_called_once_with({"nregistro": "80298", "nombre": "Ibu"})


async def test_cima_detail_upstream_error_returns_502():
    cima = MagicMock()
    cima.get_detail = AsyncMock(side_effect=Exception("CIMA down"))
    request = make_request(cima=cima, query_params={"nregistro": "80298"})
    self = MagicMock()

    await CimaDetailView.get(self, request)

    self.json.assert_called_once_with({"error": "CIMA error"}, status_code=502)


# --- NotificationSettingsView ---


async def test_notification_settings_get():
    settings_store = MagicMock()
    settings_store.get.return_value = dict(DEFAULT_NOTIFICATION_SETTINGS)
    request = make_request(notification_settings=settings_store)
    self = MagicMock()

    await NotificationSettingsView.get(self, request)

    payload = self.json.call_args.args[0]
    assert payload["enabled"] is True
    assert "available_notify_services" in payload
    assert payload["available_notify_services"] == ["notify.notify"]


async def test_notification_settings_put_success():
    settings_store = MagicMock()
    settings_store.get.return_value = {
        **DEFAULT_NOTIFICATION_SETTINGS,
        "enabled": False,
    }
    settings_store.async_update = AsyncMock(
        return_value={**DEFAULT_NOTIFICATION_SETTINGS, "enabled": False}
    )
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(
        return_value={
            "enabled": False,
            "notify_persistent": True,
            "notify_mobile": True,
            "notify_services": ["notify.notify"],
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    settings_store.async_update.assert_awaited_once()
    self.json.assert_called_once()


async def test_notification_settings_put_multiple_services():
    settings_store = MagicMock()
    settings_store.get.return_value = dict(DEFAULT_NOTIFICATION_SETTINGS)
    settings_store.async_update = AsyncMock(
        return_value=dict(DEFAULT_NOTIFICATION_SETTINGS)
    )
    request = make_request(
        notification_settings=settings_store,
        notify_services={"notify": {}, "mobile_app_phone": {}},
    )
    request.json = AsyncMock(
        return_value={
            "enabled": True,
            "notify_persistent": True,
            "notify_mobile": True,
            "notify_services": ["notify.notify", "notify.mobile_app_phone"],
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    settings_store.async_update.assert_awaited_once()
    updated = settings_store.async_update.call_args.args[0]
    assert updated["notify_services"] == ["notify.notify", "notify.mobile_app_phone"]
    self.json.assert_called_once()


async def test_notification_settings_put_enabled_without_channel():
    settings_store = MagicMock()
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(
        return_value={
            "enabled": True,
            "notify_persistent": False,
            "notify_mobile": False,
            "notify_services": ["notify.notify"],
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    self.json.assert_called_once()
    assert self.json.call_args.kwargs["status_code"] == 400


async def test_notification_settings_put_unknown_service():
    settings_store = MagicMock()
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(
        return_value={
            "enabled": True,
            "notify_persistent": True,
            "notify_mobile": True,
            "notify_services": ["notify.unknown_device"],
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    self.json.assert_called_once()
    assert self.json.call_args.kwargs["status_code"] == 400


async def test_notification_settings_put_partially_unknown_service():
    settings_store = MagicMock()
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(
        return_value={
            "enabled": True,
            "notify_persistent": True,
            "notify_mobile": True,
            "notify_services": ["notify.notify", "notify.unknown_device"],
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    self.json.assert_called_once()
    assert self.json.call_args.kwargs["status_code"] == 400
    error = self.json.call_args.args[0]["error"]
    assert "notify.unknown_device" in error


async def test_notification_settings_put_empty_services_with_mobile_enabled():
    settings_store = MagicMock()
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(
        return_value={
            "enabled": True,
            "notify_persistent": True,
            "notify_mobile": True,
            "notify_services": [],
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    self.json.assert_called_once()
    assert self.json.call_args.kwargs["status_code"] == 400


async def test_notification_settings_put_not_a_list():
    settings_store = MagicMock()
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(
        return_value={
            "enabled": True,
            "notify_persistent": True,
            "notify_mobile": True,
            "notify_services": "notify.notify",
        }
    )
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    self.json.assert_called_once()
    assert self.json.call_args.kwargs["status_code"] == 400


async def test_notification_settings_put_invalid_json():
    settings_store = MagicMock()
    request = make_request(notification_settings=settings_store)
    request.json = AsyncMock(side_effect=Exception("bad json"))
    self = MagicMock()

    await NotificationSettingsView.put(self, request)

    self.json.assert_called_once_with({"error": "Invalid JSON"}, status_code=400)

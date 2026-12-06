from homeassistant.components.http import HomeAssistantView

from .const import DOMAIN
from .notification_settings import get_available_notify_services
from .storage import NotFoundError, StorageError


def _validate_notification_settings(hass, body: dict) -> str | None:
    """Return an error message if invalid, else None."""
    enabled = bool(body.get("enabled"))
    notify_persistent = bool(body.get("notify_persistent"))
    notify_mobile = bool(body.get("notify_mobile"))
    notify_services = body.get("notify_services")

    if not isinstance(notify_services, list):
        return "notify_services must be a list of notify.* services"

    if enabled and not notify_persistent and not notify_mobile:
        return "At least one delivery channel is required when reminders are enabled"

    if notify_mobile:
        if not notify_services:
            return "At least one notify service is required when mobile push is enabled"
        available = get_available_notify_services(hass)
        for notify_service in notify_services:
            if not isinstance(notify_service, str) or not notify_service.startswith(
                "notify."
            ):
                return (
                    "notify_services must contain notify.* services "
                    f"(got: {notify_service!r})"
                )
            if notify_service not in available:
                return f"Unknown notify service: {notify_service}"

    return None


def _settings_response(hass, settings_store):
    settings = settings_store.get()
    return {
        **settings,
        "available_notify_services": get_available_notify_services(hass),
    }


class NotificationSettingsView(HomeAssistantView):
    url = "/api/farmaciola/notifications/settings"
    name = "api:farmaciola:notifications:settings"
    requires_auth = True

    async def get(self, request):
        hass = request.app["hass"]
        settings_store = hass.data[DOMAIN]["notification_settings"]
        return self.json(_settings_response(hass, settings_store))

    async def put(self, request):
        hass = request.app["hass"]
        settings_store = hass.data[DOMAIN]["notification_settings"]
        try:
            body = await request.json()
        except Exception:
            return self.json({"error": "Invalid JSON"}, status_code=400)

        raw_services = body.get("notify_services")
        updates = {
            "enabled": bool(body.get("enabled")),
            "notify_persistent": bool(body.get("notify_persistent")),
            "notify_mobile": bool(body.get("notify_mobile")),
            "notify_services": (
                [s.strip() for s in raw_services if isinstance(s, str) and s.strip()]
                if isinstance(raw_services, list)
                else raw_services
                if raw_services is not None
                else []
            ),
        }
        error = _validate_notification_settings(hass, updates)
        if error:
            return self.json({"error": error}, status_code=400)

        await settings_store.async_update(updates)
        return self.json(_settings_response(hass, settings_store))


def _storage_error_response(view, err: StorageError):
    status = 404 if isinstance(err, NotFoundError) else 400
    return view.json({"error": str(err)}, status_code=status)


class CabinetsView(HomeAssistantView):
    url = "/api/farmaciola/cabinets"
    name = "api:farmaciola:cabinets"
    requires_auth = True

    async def get(self, request):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        return self.json(storage.get_cabinets())

    async def post(self, request):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        try:
            data = await request.json()
        except Exception:
            return self.json({"error": "Invalid JSON"}, status_code=400)
        if not isinstance(data, dict):
            return self.json({"error": "Invalid JSON"}, status_code=400)
        try:
            cabinet_id = await storage.add_cabinet(data)
        except StorageError as err:
            return _storage_error_response(self, err)
        return self.json(storage.get_cabinet(cabinet_id), status_code=201)


class CabinetsOrderView(HomeAssistantView):
    url = "/api/farmaciola/cabinets/order"
    name = "api:farmaciola:cabinets:order"
    requires_auth = True

    async def put(self, request):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        try:
            body = await request.json()
        except Exception:
            return self.json({"error": "Invalid JSON"}, status_code=400)
        ids = body.get("ids") if isinstance(body, dict) else None
        try:
            await storage.reorder_cabinets(ids)
        except StorageError as err:
            return _storage_error_response(self, err)
        return self.json(storage.get_cabinets())


class CabinetView(HomeAssistantView):
    url = "/api/farmaciola/cabinets/{cabinet_id}"
    name = "api:farmaciola:cabinet"
    requires_auth = True

    async def get(self, request, cabinet_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        cabinet = storage.get_cabinet(cabinet_id)
        if cabinet is None:
            return self.json({"error": "Not found"}, status_code=404)
        return self.json(cabinet)

    async def put(self, request, cabinet_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        try:
            data = await request.json()
        except Exception:
            return self.json({"error": "Invalid JSON"}, status_code=400)
        if not isinstance(data, dict):
            return self.json({"error": "Invalid JSON"}, status_code=400)
        try:
            found = await storage.update_cabinet(cabinet_id, data)
        except StorageError as err:
            return _storage_error_response(self, err)
        if not found:
            return self.json({"error": "Not found"}, status_code=404)
        return self.json(storage.get_cabinet(cabinet_id))

    async def delete(self, request, cabinet_id):
        """Delete a cabinet. ``?move_to=<id>`` moves its medicines; otherwise they are deleted."""
        storage = request.app["hass"].data[DOMAIN]["storage"]
        move_to = request.query.get("move_to") or None
        try:
            await storage.delete_cabinet(cabinet_id, move_to=move_to)
        except StorageError as err:
            return _storage_error_response(self, err)
        return self.json({"ok": True})


class CabinetMedicinesView(HomeAssistantView):
    url = "/api/farmaciola/cabinets/{cabinet_id}/medicines"
    name = "api:farmaciola:cabinet:medicines"
    requires_auth = True

    async def get(self, request, cabinet_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        if storage.get_cabinet(cabinet_id) is None:
            return self.json({"error": "Not found"}, status_code=404)
        return self.json(storage.get_list(cabinet_id))

    async def post(self, request, cabinet_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        try:
            data = await request.json()
        except Exception:
            return self.json({"error": "Invalid JSON"}, status_code=400)
        if not isinstance(data, dict):
            return self.json({"error": "Invalid JSON"}, status_code=400)
        try:
            medicine_id = await storage.add_medicine(data, cabinet_id=cabinet_id)
        except StorageError as err:
            return _storage_error_response(self, err)
        return self.json(storage.get_by_id(medicine_id), status_code=201)


class MedicinesView(HomeAssistantView):
    """Read-only aggregate of every medicine across all cabinets ("All" view)."""

    url = "/api/farmaciola/medicines"
    name = "api:farmaciola:medicines"
    requires_auth = True

    async def get(self, request):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        return self.json(storage.get_list())


class MedicineView(HomeAssistantView):
    url = "/api/farmaciola/medicines/{medicine_id}"
    name = "api:farmaciola:medicine"
    requires_auth = True

    async def get(self, request, medicine_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        med = storage.get_by_id(medicine_id)
        if med is None:
            return self.json({"error": "Not found"}, status_code=404)
        return self.json(med)

    async def put(self, request, medicine_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        try:
            data = await request.json()
        except Exception:
            return self.json({"error": "Invalid JSON"}, status_code=400)
        try:
            updated = await storage.update_medicine(medicine_id, data)
        except StorageError as err:
            return _storage_error_response(self, err)
        if not updated:
            return self.json({"error": "Not found"}, status_code=404)
        return self.json(storage.get_by_id(medicine_id))

    async def delete(self, request, medicine_id):
        storage = request.app["hass"].data[DOMAIN]["storage"]
        if not await storage.delete_medicine(medicine_id):
            return self.json({"error": "Not found"}, status_code=404)
        return self.json({"ok": True})


class CimaSearchView(HomeAssistantView):
    url = "/api/farmaciola/cima/search"
    name = "api:farmaciola:cima:search"
    requires_auth = True

    async def get(self, request):
        cima = request.app["hass"].data[DOMAIN]["cima"]
        query = request.query.get("q", "").strip()
        if not query:
            return self.json([])
        try:
            results = await cima.search(query)
        except Exception:
            return self.json([], status_code=502)
        return self.json(results)


class CimaDetailView(HomeAssistantView):
    url = "/api/farmaciola/cima/medicamento"
    name = "api:farmaciola:cima:medicamento"
    requires_auth = True

    async def get(self, request):
        cima = request.app["hass"].data[DOMAIN]["cima"]
        nregistro = request.query.get("nregistro", "").strip()
        if not nregistro:
            return self.json({"error": "nregistro required"}, status_code=400)
        try:
            detail = await cima.get_detail(nregistro)
        except Exception:
            return self.json({"error": "CIMA error"}, status_code=502)
        return self.json(detail)

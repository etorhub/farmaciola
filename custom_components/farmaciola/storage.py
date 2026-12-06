import uuid
from datetime import datetime, timezone

from homeassistant.helpers.storage import Store

from .const import (
    DEFAULT_CABINET_ICON,
    MAX_CABINET_NAME_LENGTH,
    STORAGE_KEY,
    STORAGE_VERSION,
    default_cabinet_name,
)


class StorageError(ValueError):
    """Raised for invalid storage operations (maps to HTTP 400 in the API)."""


class NotFoundError(StorageError):
    """Raised when a cabinet or medicine does not exist (HTTP 404)."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class FarmaciolaStorage:
    """Persistent storage of cabinets (farmaciolas) and their medicines.

    Layout: ``{"cabinets": {id: cabinet}, "medicines": {id: medicine}}`` where
    each medicine carries a ``cabinet_id``. The legacy layout (a flat
    ``{id: medicine}`` dict) is migrated on load into a default cabinet.
    There is always at least one cabinet.
    """

    def __init__(self, hass):
        self._hass = hass
        self._store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._cabinets: dict[str, dict] = {}
        self._medicines: dict[str, dict] = {}

    async def async_load(self) -> "FarmaciolaStorage":
        data = await self._store.async_load() or {}
        dirty = False
        if "cabinets" in data and "medicines" in data:
            self._cabinets = data["cabinets"]
            self._medicines = data["medicines"]
        else:
            # Legacy layout: flat dict of medicines.
            self._cabinets = {}
            self._medicines = data
            dirty = bool(data)
        if not self._cabinets:
            language = getattr(getattr(self._hass, "config", None), "language", None)
            cabinet = self._new_cabinet({"name": default_cabinet_name(language)}, 0)
            self._cabinets[cabinet["id"]] = cabinet
            dirty = True
        default_id = self._first_cabinet_id()
        for med in self._medicines.values():
            if med.get("cabinet_id") not in self._cabinets:
                med["cabinet_id"] = default_id
                dirty = True
        if dirty:
            await self._save()
        return self

    async def _save(self):
        await self._store.async_save(
            {"cabinets": self._cabinets, "medicines": self._medicines}
        )

    def _first_cabinet_id(self) -> str:
        return self.get_cabinets()[0]["id"]

    # ------------------------------------------------------------------ cabinets

    @staticmethod
    def _clean_cabinet_fields(data: dict, partial: bool = False) -> dict:
        out: dict = {}
        if "name" in data or not partial:
            name = data.get("name")
            if not isinstance(name, str) or not name.strip():
                raise StorageError("Cabinet name is required")
            name = name.strip()
            if len(name) > MAX_CABINET_NAME_LENGTH:
                raise StorageError(
                    f"Cabinet name too long (max {MAX_CABINET_NAME_LENGTH})"
                )
            out["name"] = name
        if "icon" in data or not partial:
            icon = data.get("icon") or DEFAULT_CABINET_ICON
            if not isinstance(icon, str) or not icon.startswith("mdi:"):
                raise StorageError("icon must be an mdi:* icon")
            out["icon"] = icon
        if "description" in data or not partial:
            desc = data.get("description") or ""
            if not isinstance(desc, str):
                raise StorageError("description must be a string")
            out["description"] = desc.strip()
        if "area_id" in data or not partial:
            area = data.get("area_id") or None
            if area is not None and not isinstance(area, str):
                raise StorageError("area_id must be a string")
            out["area_id"] = area
        return out

    def _new_cabinet(self, data: dict, order: int) -> dict:
        now = _now()
        return {
            **self._clean_cabinet_fields(data),
            "id": str(uuid.uuid4()),
            "order": order,
            "created_at": now,
            "updated_at": now,
        }

    def get_cabinets(self) -> list[dict]:
        return sorted(
            self._cabinets.values(), key=lambda c: (c.get("order", 0), c["created_at"])
        )

    def get_cabinet(self, cabinet_id: str) -> dict | None:
        return self._cabinets.get(cabinet_id)

    async def add_cabinet(self, data: dict) -> str:
        order = max((c.get("order", 0) for c in self._cabinets.values()), default=-1)
        cabinet = self._new_cabinet(data, order + 1)
        self._cabinets[cabinet["id"]] = cabinet
        await self._save()
        return cabinet["id"]

    async def update_cabinet(self, cabinet_id: str, data: dict) -> bool:
        if cabinet_id not in self._cabinets:
            return False
        updates = self._clean_cabinet_fields(data, partial=True)
        self._cabinets[cabinet_id] = {
            **self._cabinets[cabinet_id],
            **updates,
            "updated_at": _now(),
        }
        await self._save()
        return True

    async def reorder_cabinets(self, ids: list[str]) -> None:
        if (
            not isinstance(ids, list)
            or len(ids) != len(self._cabinets)
            or set(ids) != set(self._cabinets)
        ):
            raise StorageError("ids must list every cabinet exactly once")
        for position, cabinet_id in enumerate(ids):
            self._cabinets[cabinet_id]["order"] = position
        await self._save()

    async def delete_cabinet(self, cabinet_id: str, move_to: str | None = None) -> None:
        """Delete a cabinet; move its medicines to ``move_to`` or delete them."""
        if cabinet_id not in self._cabinets:
            raise NotFoundError("Cabinet not found")
        if len(self._cabinets) <= 1:
            raise StorageError("Cannot delete the last cabinet")
        if move_to is not None and (
            move_to == cabinet_id or move_to not in self._cabinets
        ):
            raise StorageError("Invalid move_to cabinet")
        for med_id, med in list(self._medicines.items()):
            if med.get("cabinet_id") != cabinet_id:
                continue
            if move_to is not None:
                med["cabinet_id"] = move_to
            else:
                del self._medicines[med_id]
        del self._cabinets[cabinet_id]
        await self._save()

    # ----------------------------------------------------------------- medicines

    def get_all(self, cabinet_id: str | None = None) -> list[dict]:
        return [
            m
            for m in self._medicines.values()
            if cabinet_id is None or m.get("cabinet_id") == cabinet_id
        ]

    def get_list(self, cabinet_id: str | None = None) -> list[dict]:
        """Return medicines without foto_manual for lightweight list responses."""
        result = []
        for med in self.get_all(cabinet_id):
            item = {k: v for k, v in med.items() if k != "foto_manual"}
            item["has_foto_manual"] = bool(med.get("foto_manual"))
            result.append(item)
        return result

    def get_by_id(self, medicine_id: str) -> dict | None:
        return self._medicines.get(medicine_id)

    async def add_medicine(self, data: dict, cabinet_id: str | None = None) -> str:
        cabinet_id = cabinet_id or data.get("cabinet_id") or self._first_cabinet_id()
        if cabinet_id not in self._cabinets:
            raise NotFoundError("Cabinet not found")
        medicine_id = str(uuid.uuid4())
        now = _now()
        self._medicines[medicine_id] = {
            **data,
            "id": medicine_id,
            "cabinet_id": cabinet_id,
            "notified_at": None,
            "created_at": now,
            "updated_at": now,
        }
        await self._save()
        return medicine_id

    async def update_medicine(self, medicine_id: str, data: dict) -> bool:
        if medicine_id not in self._medicines:
            return False
        if "cabinet_id" in data and data["cabinet_id"] not in self._cabinets:
            raise NotFoundError("Cabinet not found")
        original_created_at = self._medicines[medicine_id]["created_at"]
        self._medicines[medicine_id] = {
            **self._medicines[medicine_id],
            **data,
            "id": medicine_id,
            "created_at": original_created_at,
            "updated_at": _now(),
        }
        await self._save()
        return True

    async def delete_medicine(self, medicine_id: str) -> bool:
        if medicine_id not in self._medicines:
            return False
        del self._medicines[medicine_id]
        await self._save()
        return True

    async def mark_notified(self, medicine_id: str) -> None:
        if medicine_id in self._medicines:
            self._medicines[medicine_id]["notified_at"] = _now()
            await self._save()

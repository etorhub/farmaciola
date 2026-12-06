DOMAIN = "farmaciola"
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}.medicines"
STORAGE_NOTIFICATION_SETTINGS_KEY = f"{DOMAIN}.notification_settings"
CIMA_BASE_URL = "https://cima.aemps.es/cima/rest"
DEFAULT_NOTIFY_SERVICE = "notify.notify"
CONF_NOTIFY_SERVICE = "notify_service"

DEFAULT_NOTIFICATION_SETTINGS = {
    "enabled": True,
    "notify_persistent": True,
    "notify_mobile": True,
    "notify_services": [DEFAULT_NOTIFY_SERVICE],
}

DEFAULT_CABINET_ICON = "mdi:medical-bag"
MAX_CABINET_NAME_LENGTH = 60
DEFAULT_CABINET_NAMES = {"en": "Medicine cabinet"}
FALLBACK_CABINET_NAME = "Farmaciola"


def default_cabinet_name(language: object) -> str:
    """Return the default cabinet name for a Home Assistant language code."""
    if isinstance(language, str):
        return DEFAULT_CABINET_NAMES.get(
            language.split("-")[0].lower(), FALLBACK_CABINET_NAME
        )
    return FALLBACK_CABINET_NAME

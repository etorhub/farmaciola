from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch
from custom_components.farmaciola.scheduler import (
    async_setup_scheduler,
    check_expiry_and_notify,
)


def _month_offset(months: int) -> date:
    """Return the first day of the month that is `months` away from today."""
    today = date.today()
    total_months = today.year * 12 + today.month - 1 + months
    year, month = divmod(total_months, 12)
    return date(year, month + 1, 1)


def make_medicine(expiry_date, notified=False, med_id="abc-123", nombre="Test Med"):
    return {
        "id": med_id,
        "nombre": nombre,
        "fecha_caducidad": expiry_date.isoformat() if expiry_date else None,
        "notified_at": "2024-01-01T00:00:00Z" if notified else None,
    }


def default_settings(**kwargs):
    return {
        "enabled": True,
        "notify_persistent": True,
        "notify_mobile": True,
        "notify_services": ["notify.notify"],
        **kwargs,
    }


def make_hass(notify_services=None):
    hass = MagicMock()
    hass.services.async_call = MagicMock()
    services = notify_services if notify_services is not None else {"notify": {}}
    hass.services.async_services.return_value = {"notify": services}
    return hass


async def test_notifies_when_expiry_this_month():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    assert hass.services.async_call.call_count == 2  # persistent + mobile
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_notifies_when_expiry_past_month():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(-1))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    assert hass.services.async_call.call_count == 2
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_no_notification_when_disabled():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings(enabled=False))

    hass.services.async_call.assert_not_called()
    storage.mark_notified.assert_not_called()


async def test_persistent_only():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(
        hass,
        storage,
        default_settings(notify_mobile=False),
    )

    assert hass.services.async_call.call_count == 1
    call = hass.services.async_call.call_args
    assert call.args[0] == "persistent_notification"
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_mobile_only():
    hass = make_hass({"notify": {}})
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(
        hass,
        storage,
        default_settings(notify_persistent=False),
    )

    assert hass.services.async_call.call_count == 1
    call = hass.services.async_call.call_args
    assert call.args[0] == "notify"
    assert call.args[1] == "notify"
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_mobile_skipped_when_service_missing():
    hass = make_hass({"other": {}})
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    assert hass.services.async_call.call_count == 1
    assert hass.services.async_call.call_args.args[0] == "persistent_notification"
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_no_notification_when_next_month():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(1))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    hass.services.async_call.assert_not_called()


async def test_no_notification_when_already_notified():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0), notified=True)]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    hass.services.async_call.assert_not_called()


async def test_no_notification_when_no_expiry_date():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [
        {"id": "x", "nombre": "X", "fecha_caducidad": None, "notified_at": None}
    ]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    hass.services.async_call.assert_not_called()


async def test_no_notification_when_future_month():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(3))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    hass.services.async_call.assert_not_called()


async def test_no_notification_when_no_caduca():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [
        {
            "id": "x",
            "nombre": "X",
            "no_caduca": True,
            "fecha_caducidad": _month_offset(0).isoformat(),
            "notified_at": None,
        }
    ]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    hass.services.async_call.assert_not_called()


async def test_invalid_date_format_skipped():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = [
        {
            "id": "x",
            "nombre": "X",
            "fecha_caducidad": "not-a-date",
            "notified_at": None,
        }
    ]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    hass.services.async_call.assert_not_called()


async def test_no_mark_when_both_channels_fail():
    hass = make_hass({})
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(
        hass,
        storage,
        default_settings(notify_persistent=False, notify_services=["notify.missing"]),
    )

    hass.services.async_call.assert_not_called()
    storage.mark_notified.assert_not_called()


async def test_mobile_multiple_services_all_valid():
    hass = make_hass({"notify": {}, "mobile_app_a": {}, "mobile_app_b": {}})
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(
        hass,
        storage,
        default_settings(
            notify_persistent=False,
            notify_services=[
                "notify.notify",
                "notify.mobile_app_a",
                "notify.mobile_app_b",
            ],
        ),
    )

    assert hass.services.async_call.call_count == 3
    called_services = {c.args[1] for c in hass.services.async_call.call_args_list}
    assert called_services == {"notify", "mobile_app_a", "mobile_app_b"}
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_mobile_multiple_services_one_missing():
    hass = make_hass({"notify": {}})
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(
        hass,
        storage,
        default_settings(
            notify_persistent=False,
            notify_services=["notify.notify", "notify.missing"],
        ),
    )

    assert hass.services.async_call.call_count == 1
    assert hass.services.async_call.call_args.args[1] == "notify"
    storage.mark_notified.assert_awaited_once_with("abc-123")


async def test_mobile_all_services_missing_no_mark():
    hass = make_hass({})
    storage = MagicMock()
    storage.get_all.return_value = [make_medicine(_month_offset(0))]
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(
        hass,
        storage,
        default_settings(
            notify_persistent=False,
            notify_services=["notify.missing_a", "notify.missing_b"],
        ),
    )

    hass.services.async_call.assert_not_called()
    storage.mark_notified.assert_not_called()


async def test_async_setup_scheduler_returns_unsub():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.return_value = []
    settings_store = MagicMock()
    settings_store.get.return_value = default_settings()
    mock_unsub = MagicMock()

    with patch(
        "custom_components.farmaciola.scheduler.async_track_time_interval",
        return_value=mock_unsub,
    ) as mock_track:
        unsub = await async_setup_scheduler(hass, storage, settings_store)

    assert unsub is mock_unsub
    mock_track.assert_called_once()


async def test_async_setup_scheduler_initial_tick_exception():
    hass = make_hass()
    storage = MagicMock()
    storage.get_all.side_effect = Exception("storage failure")
    settings_store = MagicMock()
    settings_store.get.return_value = default_settings()
    mock_unsub = MagicMock()

    with patch(
        "custom_components.farmaciola.scheduler.async_track_time_interval",
        return_value=mock_unsub,
    ):
        unsub = await async_setup_scheduler(hass, storage, settings_store)

    assert unsub is mock_unsub


async def test_message_includes_cabinet_name():
    hass = make_hass()
    storage = MagicMock()
    med = make_medicine(_month_offset(0))
    med["cabinet_id"] = "c1"
    storage.get_all.return_value = [med]
    storage.get_cabinet.return_value = {"id": "c1", "name": "Beach house"}
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    storage.get_cabinet.assert_called_with("c1")
    messages = [c.args[2]["message"] for c in hass.services.async_call.call_args_list]
    assert messages and all("Beach house" in m for m in messages)


async def test_notifies_medicines_from_multiple_cabinets():
    hass = make_hass()
    storage = MagicMock()
    m1 = make_medicine(_month_offset(0), med_id="m1")
    m1["cabinet_id"] = "c1"
    m2 = make_medicine(_month_offset(-1), med_id="m2")
    m2["cabinet_id"] = "c2"
    storage.get_all.return_value = [m1, m2]
    storage.get_cabinet.side_effect = lambda cid: {"id": cid, "name": f"Cab {cid}"}
    storage.mark_notified = AsyncMock()

    await check_expiry_and_notify(hass, storage, default_settings())

    assert storage.mark_notified.await_count == 2

"""Devices: listing them and pairing without leaving Game Mode."""

import pytest

PHONE = "a1b2c3d4_e5f6"
TABLET = "0123456789abcdef"


def device(name, pairing="none", reachable=True, key="1A2B3C4D"):
    return {"name": name, "pairing": pairing, "reachable": reachable, "key": key}


def listed(deck):
    return {d["id"]: d for d in deck.state()["devices"]}


@pytest.fixture
def phone(deck):
    """KDE Connect is on and sees one unpaired phone."""
    deck.set(devices={PHONE: device("Phone")})
    deck.use("always_on")
    return PHONE


def test_devices_are_listed_paired_first(deck):
    deck.set(devices={
        PHONE: device("Phone"),
        TABLET: device("Tablet", pairing="paired", reachable=False),
    })
    deck.use("always_on")
    assert deck.state()["devices"] == [
        {
            "id": TABLET,
            "name": "Tablet",
            "paired": True,
            "reachable": False,
            "requested_by_us": False,
            "requested_by_them": False,
            "verification_key": None,
        },
        {
            "id": PHONE,
            "name": "Phone",
            "paired": False,
            "reachable": True,
            "requested_by_us": False,
            "requested_by_them": False,
            "verification_key": None,
        },
    ]


def test_reading_devices_never_starts_kde_connect(deck):
    deck.set(devices={PHONE: device("Phone", pairing="paired")})
    assert deck.state()["devices"] == []
    assert deck.backend.look_for_devices()["ok"] is False
    assert deck.backend.unpair(PHONE)["ok"] is False
    assert deck.daemon is None


def test_desktop_modes_devices_are_not_touched(deck):
    deck.desktop_mode()
    deck.desktop_daemon()
    deck.set(devices={PHONE: device("Phone", pairing="paired")})
    deck.use("always_on")
    assert deck.state()["devices"] == []
    assert deck.backend.unpair(PHONE)["ok"] is False
    assert deck.read("devices")[PHONE]["pairing"] == "paired"


def test_a_device_that_vanishes_while_being_read_is_skipped(deck, phone):
    deck.set(vanished=["gone"])
    assert list(listed(deck)) == [phone]


def test_requesting_pairing_shows_the_key_and_can_be_cancelled(deck, phone):
    assert deck.backend.request_pairing(phone)["ok"]
    assert listed(deck)[phone]["requested_by_us"] is True
    assert listed(deck)[phone]["verification_key"] == "1A2B3C4D"
    assert deck.backend.cancel_pairing(phone)["ok"]
    assert listed(deck)[phone]["requested_by_us"] is False
    assert listed(deck)[phone]["verification_key"] is None


def test_accepting_a_request_from_a_device(deck, phone):
    deck.set(devices={PHONE: device("Phone", pairing="requested_by_peer")})
    assert listed(deck)[phone]["requested_by_them"] is True
    assert listed(deck)[phone]["verification_key"] == "1A2B3C4D"
    assert deck.backend.accept_pairing(phone)["ok"]
    assert listed(deck)[phone]["paired"] is True


def test_rejecting_a_request_from_a_device(deck, phone):
    deck.set(devices={PHONE: device("Phone", pairing="requested_by_peer")})
    assert deck.backend.reject_pairing(phone)["ok"]
    assert listed(deck)[phone]["requested_by_them"] is False
    assert listed(deck)[phone]["paired"] is False


def test_unpairing(deck, phone):
    deck.set(devices={PHONE: device("Phone", pairing="paired", reachable=False)})
    assert deck.backend.unpair(phone)["ok"]
    assert deck.read("devices")[phone]["pairing"] == "none"


@pytest.mark.parametrize("action, pairing, reachable", [
    ("request_pairing", "none", False),
    ("request_pairing", "paired", True),
    ("accept_pairing", "none", True),
    ("accept_pairing", "requested", True),
    ("reject_pairing", "paired", True),
    ("cancel_pairing", "paired", True),
    ("cancel_pairing", "requested_by_peer", True),
    ("unpair", "none", True),
])
def test_an_action_that_no_longer_fits_the_device_is_refused(
    deck, phone, action, pairing, reachable
):
    """The panel can be a moment behind: a late Cancel must not undo a pairing."""
    deck.set(devices={PHONE: device("Phone", pairing=pairing, reachable=reachable)})
    result = getattr(deck.backend, action)(phone)
    assert result["ok"] is False
    assert "Phone" in result["message"]
    assert deck.read("devices")[phone]["pairing"] == pairing


@pytest.mark.parametrize("device_id", [None, 5, "", "../daemon", "a/b", "a b", "--user", "unknown", "a\n"])
def test_a_bad_device_id_is_refused(deck, phone, device_id):
    result = deck.backend.unpair(device_id)
    assert result["ok"] is False
    assert result["message"] == "That Device is no longer there"


def test_looking_for_devices_again(deck, phone):
    deck.set(nearby={TABLET: device("Tablet")})
    assert deck.backend.look_for_devices()["ok"]
    assert set(listed(deck)) == {PHONE, TABLET}


def test_pairing_needs_kde_connect_on(deck):
    result = deck.backend.request_pairing(PHONE)
    assert result["ok"] is False
    assert result["message"] == "KDE Connect must be on for this"

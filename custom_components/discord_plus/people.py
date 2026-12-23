"""Links between Discord users and Home Assistant people (``person.*``).

Set by an admin in the panel and stored in the entry options under ``people``:
``{discord_user_id: {"person": "person.sam", "home_only": bool, ...}}``.

What a link does:
- actions from Discord run with that person's HA user in the context, so the logbook and
  history show the person (and HA's own user permissions apply);
- the event ``discord_plus_klik`` gets ``person``;
- ``person.sam`` works as a target of ``send_message`` / notify: a private message to every
  Discord user linked to that person, or to their phone when that message cannot be delivered;
- rights given to ``person.sam`` in the panel work for every Discord user linked to Sam;
- a disabled or deleted HA user blocks every click of the linked Discord users;
- per link, extra rules for unlocking and moving covers: only at home, not in certain zones,
  only while someone is home, not in quiet hours, and confirmation on the phone.

A link says *who* someone is. It never gives rights by itself: those stay with admins, roles,
users and people in the rules.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import time
import hashlib
import hmac
import re
import secrets
from typing import Any

from homeassistant.const import STATE_HOME
from homeassistant.core import Event, HomeAssistant, callback, split_entity_id, valid_entity_id
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .entity_rights import needs_confirm
from .sender import async_send

PIN_ROUNDS = 100_000
_PIN = re.compile(r"^\d{4,12}$")
_PIN_HASH = re.compile(r"^[0-9a-f]{32}\$[0-9a-f]{64}$")

People = dict[str, dict[str, Any]]
PERSON_DOMAIN = "person"
ZONE_HOME = "zone.home"
PHONE_EVENT = "mobile_app_notification_action"
PHONE_TIMEOUT = 60  # seconds to answer on the phone
_SERVICE_NAME = re.compile(r"^[a-z0-9_]{1,64}$")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def is_person_id(value: str) -> bool:
    return valid_entity_id(value) and split_entity_id(value)[0] == PERSON_DOMAIN


def normalize_people(raw: Any) -> People:
    """Safe links from options or the panel: numeric Discord IDs, persons and valid extras."""
    out: People = {}
    if not isinstance(raw, Mapping):
        return out
    for user_id, link in raw.items():
        user_id = str(user_id).strip()
        if not user_id.isdigit() or not isinstance(link, Mapping):
            continue
        person = str(link.get("person") or "").strip()
        if not is_person_id(person):
            continue
        clean: dict[str, Any] = {"person": person, "home_only": bool(link.get("home_only"))}
        if link.get("someone_home"):
            clean["someone_home"] = True
        zones = [
            z for z in dict.fromkeys(str(z).strip() for z in link.get("zones") or [])
            if valid_entity_id(z) and split_entity_id(z)[0] == "zone"
        ]
        if zones:
            clean["zones"] = zones
        start, end = str(link.get("quiet_from") or ""), str(link.get("quiet_to") or "")
        if _TIME.match(start) and _TIME.match(end) and start != end:
            clean["quiet_from"], clean["quiet_to"] = start, end
        if _SERVICE_NAME.match(phone := str(link.get("phone") or "").strip()):
            clean["phone"] = phone
        if link.get("approval"):
            clean["approval"] = True
        if _PIN_HASH.match(pin_hash := str(link.get("pin_hash") or "")):
            clean["pin_hash"] = pin_hash
        out[user_id] = clean
    return out


def hash_pin(pin: str) -> str:
    """``salt$hash`` (PBKDF2-SHA256). The PIN itself is never stored."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), PIN_ROUNDS).hex()
    return f"{salt}${digest}"


def check_pin(stored: str, pin: str) -> bool:
    salt, _, digest = stored.partition("$")
    try:
        candidate = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), PIN_ROUNDS).hex()
    except ValueError:
        return False
    return hmac.compare_digest(candidate, digest)


def apply_pins(raw: Any, old: People) -> Any:
    """Links from the panel: ``pin`` (new, 4 to 12 digits) becomes ``pin_hash``; ``pin_set``
    keeps the stored hash; neither removes it. The panel never sees a hash."""
    if not isinstance(raw, Mapping):
        return raw
    out = {}
    for user_id, link in raw.items():
        if not isinstance(link, Mapping):
            continue
        link = {k: v for k, v in link.items() if k not in ("pin", "pin_set", "pin_hash")}
        pin = str(raw[user_id].get("pin") or "").strip()
        if _PIN.match(pin):
            link["pin_hash"] = hash_pin(pin)
        elif raw[user_id].get("pin_set") and (stored := (old.get(str(user_id)) or {}).get("pin_hash")):
            link["pin_hash"] = stored
        out[user_id] = link
    return out


def public_people(people: People) -> People:
    """Links for the panel: ``pin_set`` instead of the hash."""
    out = {}
    for user_id, link in people.items():
        clean = {k: v for k, v in link.items() if k != "pin_hash"}
        if link.get("pin_hash"):
            clean["pin_set"] = True
        out[user_id] = clean
    return out


def person_of(people: Mapping[str, Mapping[str, Any]], user_id: int | str) -> str | None:
    """Person entity ID linked to this Discord user, if any."""
    link = people.get(str(user_id))
    return link["person"] if link else None


def phone_of(people: Mapping[str, Mapping[str, Any]], user_id: int | str) -> str | None:
    """Notify service of the phone that confirms risky actions for this Discord user."""
    link = people.get(str(user_id))
    return link.get("phone") if link else None


@dataclass(frozen=True)
class Who:
    """Who did something, for the logbook, the context and the event."""

    name: str  # person name if linked, else the Discord name
    person: str | None  # person entity ID
    ha_user_id: str | None  # HA user of that person, if it has one


def who(hass: HomeAssistant, people: Mapping[str, Mapping[str, Any]], user_id: int, discord_name: str) -> Who:
    link = people.get(str(user_id))
    if not link:
        return Who(discord_name, None, None)
    state = hass.states.get(link["person"])
    if state is None:
        return Who(discord_name, link["person"], None)
    return Who(state.name, link["person"], state.attributes.get("user_id"))


def in_quiet_hours(now: time, start: str, end: str) -> bool:
    begin, finish = time.fromisoformat(start), time.fromisoformat(end)
    if begin < finish:
        return begin <= now < finish
    return now >= begin or now < finish  # over midnight, e.g. 23:00-07:00


def _zone(hass: HomeAssistant, zone_id: str) -> tuple[str, str] | None:
    """(state a person has inside this zone, zone name), or None if the zone is gone."""
    zone = hass.states.get(zone_id)
    if zone is None:
        return None
    return (STATE_HOME if zone_id == ZONE_HOME else zone.name), zone.name


async def async_link_block(
    hass: HomeAssistant,
    people: Mapping[str, Mapping[str, Any]],
    user_id: int,
    entity_id: str | None = None,
    action: str | None = None,
) -> tuple[str, dict[str, str]] | None:
    """Why a linked Discord user may not do this now: (text key, placeholders), or None.

    - Every click: blocked while the HA user of the linked person is disabled or deleted.
    - Only actions that ask "are you sure?" (unlock, open/close/toggle a cover): the link's
      home, zone, someone-home and quiet-hours rules. A person gone from HA counts as not home
      and as inside every blocked zone (fail safe).
    """
    link = people.get(str(user_id))
    if not link:
        return None
    state = hass.states.get(link["person"])
    name = state.name if state is not None else link["person"]
    if state is not None and (ha_user_id := state.attributes.get("user_id")):
        user = await hass.auth.async_get_user(ha_user_id)
        if user is None or not user.is_active:
            return "account_disabled", {"person": name}
    if entity_id is None or action is None or not needs_confirm(split_entity_id(entity_id)[0], action):
        return None
    where = state.state if state is not None else None
    if link.get("home_only") and where != STATE_HOME:
        return "not_home", {"person": name}
    for zone_id in link.get("zones", []):
        zone = _zone(hass, zone_id)
        if where is None or (zone is not None and where == zone[0]):
            return "in_zone", {"person": name, "zone": zone[1] if zone else zone_id}
    if link.get("someone_home") and not any(
        s.state == STATE_HOME for s in hass.states.async_all(PERSON_DOMAIN)
    ):
        return "nobody_home", {}
    if "quiet_from" in link and in_quiet_hours(dt_util.now().time(), link["quiet_from"], link["quiet_to"]):
        return "quiet_hours", {"start": link["quiet_from"], "end": link["quiet_to"]}
    return None


async def async_phone_confirm(
    hass: HomeAssistant, service: str, title: str, question: str, yes: str, no: str
) -> bool | None:
    """Ask on the phone (HA companion app, actionable notification). True/False, None = no answer.

    Raises ``HomeAssistantError`` when the notification cannot be sent.
    """
    token = secrets.token_hex(8)
    yes_id, no_id = f"DISCORD_PLUS_YES_{token}", f"DISCORD_PLUS_NO_{token}"
    answer: asyncio.Future[bool] = hass.loop.create_future()

    @callback
    def _on_action(event: Event) -> None:
        action = event.data.get("action")
        if action in (yes_id, no_id) and not answer.done():
            answer.set_result(action == yes_id)

    unsub = hass.bus.async_listen(PHONE_EVENT, _on_action)
    try:
        await hass.services.async_call(
            "notify",
            service,
            {
                "title": title,
                "message": question,
                "data": {
                    "tag": token,
                    "actions": [{"action": yes_id, "title": yes}, {"action": no_id, "title": no}],
                },
            },
            blocking=True,
        )
        async with asyncio.timeout(PHONE_TIMEOUT):
            return await answer
    except TimeoutError:
        return None
    finally:
        unsub()
        if hass.services.has_service("notify", service):
            hass.async_create_task(
                hass.services.async_call(
                    "notify", service, {"message": "clear_notification", "data": {"tag": token}}
                )
            )


def _no_linked_user(target: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="no_linked_user",
        translation_placeholders={"person": target},
    )


def resolve_targets(people: Mapping[str, Mapping[str, Any]], targets: Iterable[Any]) -> list[str]:
    """Replace ``person.*`` targets by the Discord user IDs linked to that person (for a DM)."""
    out: list[str] = []
    for target in targets:
        target = str(target).strip()
        if not target.startswith(f"{PERSON_DOMAIN}."):
            if target not in out:
                out.append(target)
            continue
        linked = sorted(uid for uid, link in people.items() if link.get("person") == target)
        if not linked:
            raise _no_linked_user(target)
        out.extend(uid for uid in linked if uid not in out)
    return out


def resolve_mentions(*, people: People, mentions: list[str]) -> list[str]:
    """``person.sam`` in ``mentions`` becomes every Discord user linked to Sam."""
    out: list[str] = []
    for item in mentions:
        item = str(item).strip()
        if not is_person_id(item):
            out.append(item)
            continue
        linked = [uid for uid, link in sorted(people.items()) if link.get("person") == item]
        if not linked:
            raise _no_linked_user(item)
        out += linked
    return list(dict.fromkeys(out))


async def async_send_people(
    hass: HomeAssistant, client: Any, targets: Iterable[Any], message: str, **kwargs: Any
) -> list[str]:
    """Send like ``async_send``; a DM to a ``person.*`` target that fails goes to their phone.

    Channels and plain user IDs behave as before (an error stops the call). For a person, each
    linked Discord user gets a DM; if that fails and the link has a phone, the text goes to the
    phone instead. Without a phone the error stands.
    """
    if kwargs.get("mentions"):
        kwargs["mentions"] = resolve_mentions(people=client.people, mentions=kwargs["mentions"])
    targets = [str(t).strip() for t in targets]
    is_person = [t.startswith(f"{PERSON_DOMAIN}.") for t in targets]
    plain = resolve_targets(client.people, [t for t, p in zip(targets, is_person) if not p])
    persons = list(dict.fromkeys(t for t, p in zip(targets, is_person) if p))
    for target in persons:  # fail before sending anything when a person has no link
        if not any(link.get("person") == target for link in client.people.values()):
            raise _no_linked_user(target)
    sent = await async_send(hass, client, plain, message, **kwargs) if plain else []
    done = set(plain)
    for target in persons:
        for uid, link in sorted(client.people.items()):
            if link.get("person") != target or uid in done:
                continue
            done.add(uid)
            try:
                sent += await async_send(hass, client, [uid], message, **kwargs)
            except HomeAssistantError:
                if not link.get("phone"):
                    raise
                embed = kwargs.get("embed") or {}
                await hass.services.async_call(
                    "notify",
                    link["phone"],
                    {
                        "title": "Discord",
                        "message": message or embed.get("description") or embed.get("title") or "…",
                    },
                    blocking=True,
                )
    return sent

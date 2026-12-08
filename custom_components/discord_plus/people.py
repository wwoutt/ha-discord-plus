"""Links between Discord users and Home Assistant people (``person.*``).

Set by an admin in the panel and stored in the entry options under ``people``:
``{discord_user_id: {"person": "person.sam", "home_only": bool}}``.

What a link does:
- actions from Discord run with that person's HA user in the context, so the logbook and
  history show the person (and HA's own user permissions apply);
- the event ``discord_plus_klik`` gets ``person``;
- ``person.sam`` works as a target of ``send_message`` / notify: a private message to every
  Discord user linked to that person;
- ``home_only``: unlocking and moving covers only while the person is home.

A link says *who* someone is. It never gives rights: those stay with admins, roles and users.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.const import STATE_HOME
from homeassistant.core import HomeAssistant, split_entity_id, valid_entity_id
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .entity_rights import needs_confirm

People = dict[str, dict[str, Any]]
PERSON_DOMAIN = "person"


def normalize_people(raw: Any) -> People:
    """Safe links from options or the panel: numeric Discord IDs and existing-looking persons."""
    out: People = {}
    if not isinstance(raw, Mapping):
        return out
    for user_id, link in raw.items():
        user_id = str(user_id).strip()
        if not user_id.isdigit() or not isinstance(link, Mapping):
            continue
        person = str(link.get("person") or "").strip()
        if not valid_entity_id(person) or split_entity_id(person)[0] != PERSON_DOMAIN:
            continue
        out[user_id] = {"person": person, "home_only": bool(link.get("home_only"))}
    return out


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


def blocked_away(
    hass: HomeAssistant, people: Mapping[str, Mapping[str, Any]], user_id: int, entity_id: str, action: str
) -> str | None:
    """Name of the linked person if this action is blocked because they are not home, else None.

    Only for actions that ask "are you sure?" (unlock, open/close/toggle a cover) and only for
    links with ``home_only``. A person that is gone from HA counts as not home.
    """
    link = people.get(str(user_id))
    if not link or not link.get("home_only"):
        return None
    if not needs_confirm(split_entity_id(entity_id)[0], action):
        return None
    state = hass.states.get(link["person"])
    if state is not None and state.state == STATE_HOME:
        return None
    return state.name if state is not None else link["person"]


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
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="no_linked_user",
                translation_placeholders={"person": target},
            )
        out.extend(uid for uid in linked if uid not in out)
    return out

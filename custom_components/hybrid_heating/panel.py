"""Sidebar panel registration for Hybrid Heating Controller."""

from __future__ import annotations

from pathlib import Path
from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PANEL_URL_PATH, SIDEBAR_TITLES, STATIC_URL_PATH, VERSION


async def async_register_panel(hass: HomeAssistant, entry_id: str) -> None:
    domain_data = hass.data.setdefault(DOMAIN, {})
    frontend_dir = str(Path(__file__).parent / "frontend")

    if not domain_data.get("static_registered"):
        await hass.http.async_register_static_paths([
            StaticPathConfig(STATIC_URL_PATH, frontend_dir, cache_headers=False)
        ])
        domain_data["static_registered"] = True

    if not domain_data.get("card_registered"):
        card_url = f"{STATIC_URL_PATH}/hybrid-heating-card.js?v={VERSION}"
        beta_card_url = f"{STATIC_URL_PATH}/hybrid-heating-beta-card.js?v={VERSION}"
        if hasattr(frontend, "add_extra_js_url"):
            frontend.add_extra_js_url(hass, card_url)
            frontend.add_extra_js_url(hass, beta_card_url)
        domain_data["card_registered"] = True

    lang = (hass.config.language or "en").split("-")[0].lower()
    sidebar_title = SIDEBAR_TITLES.get(lang, SIDEBAR_TITLES["en"])

    # If the exact same panel is already registered (e.g. during Settings save & reload),
    # do NOT remove and re-register it — removing the panel causes HA's frontend router
    # to immediately redirect the user away to the default dashboard!
    if (
        domain_data.get("panel_registered")
        and domain_data.get("panel_entry_id") == entry_id
        and domain_data.get("panel_version") == VERSION
        and domain_data.get("panel_title") == sidebar_title
    ):
        return

    if domain_data.get("panel_registered"):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name="hybrid-heating-panel",
        frontend_url_path=PANEL_URL_PATH,
        sidebar_title=sidebar_title,
        sidebar_icon="mdi:home-thermometer",
        module_url=f"{STATIC_URL_PATH}/hybrid-heating-panel.js?v={VERSION}",
        embed_iframe=False,
        require_admin=False,
        config={
            "entry_id": entry_id,
            "static_url": STATIC_URL_PATH,
            "version": VERSION,
        },
    )
    domain_data["panel_registered"] = True
    domain_data["panel_entry_id"] = entry_id
    domain_data["panel_version"] = VERSION
    domain_data["panel_title"] = sidebar_title


def async_unregister_panel(hass: HomeAssistant) -> None:
    domain_data = hass.data.get(DOMAIN, {})
    if domain_data.get("panel_registered"):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
        domain_data["panel_registered"] = False
        domain_data.pop("panel_entry_id", None)
        domain_data.pop("panel_version", None)
        domain_data.pop("panel_title", None)


async def async_sync_panel_language(hass: HomeAssistant) -> None:
    """Re-syncs the server-side default sidebar title if HA core language changes."""
    domain_data = hass.data.get(DOMAIN, {})
    entry_id = domain_data.get("panel_entry_id")
    if not entry_id or not domain_data.get("panel_registered"):
        return
    await async_register_panel(hass, entry_id)

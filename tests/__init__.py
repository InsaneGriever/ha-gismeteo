"""Tests for GisMeteo integration."""

from pathlib import Path

from homeassistant.config_entries import SOURCE_USER, ConfigEntry


def load_fixture(name: str) -> str:
    """Read an integration fixture."""
    return (Path(__file__).parent / "fixtures" / name).read_text(encoding="utf-8")


class MockConfigEntry(ConfigEntry):
    """Config entry with defaults for the integration tests."""

    def __init__(self, *, title="Home", source=SOURCE_USER, options=None, **kwargs):
        super().__init__(
            title=title,
            source=source,
            options=options or {},
            discovery_keys={},
            version=1,
            minor_version=1,
            subentries_data=(),
            unique_id=kwargs.pop("unique_id", None),
            **kwargs,
        )

    def add_to_hass(self, hass):
        """Add an entry without loading it."""
        hass.config_entries._entries[self.entry_id] = self

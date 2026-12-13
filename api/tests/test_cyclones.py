from datetime import UTC, datetime

from mitaungkot.engine.route import RouteGrid
from mitaungkot.marine import cyclones

ITEM = """<item><gdacs:eventtype>TC</gdacs:eventtype><gdacs:iscurrent>{current}</gdacs:iscurrent><gdacs:eventname>{name}</gdacs:eventname>
<gdacs:todate>Sun, 13 Dec 2026 00:00:00 GMT</gdacs:todate><geo:Point><geo:lat>8.0</geo:lat><geo:long>96.0</geo:long></geo:Point></item>"""


def feed(*items: str) -> str:
    return ('<rss xmlns:gdacs="http://www.gdacs.org" xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#"><channel>'
            + "".join(items) + "</channel></rss>")


def test_only_current_storms_are_read():
    now = datetime(2026, 12, 13, 6, tzinfo=UTC)
    xml = feed(ITEM.format(current="true", name="NEAR"), ITEM.format(current="false", name="OLD"))
    assert [s["name"] for s in cyclones.parse(xml, now)] == ["NEAR"]
    assert cyclones.parse(xml, datetime(2026, 12, 16, tzinfo=UTC)) == []


def test_a_close_storm_stops_and_a_broken_feed_is_not_called_clear(monkeypatch):
    now = datetime.now(UTC)

    class Settings:
        storm_feed_url, storm_radius_km = "http://feed.test", 400.0

    monkeypatch.setattr(cyclones, "get_settings", lambda: Settings())
    monkeypatch.setattr(cyclones, "current", lambda url, at: [{"name": "X", "lat": 8.0, "lon": 96.0}])
    assert cyclones.nearby(7.8, 98.4, now)["status"] == "storm"
    assert cyclones.nearby(-6.0, 120.0, now)["status"] == "clear"
    monkeypatch.setattr(cyclones, "current", lambda url, at: None)
    assert cyclones.nearby(7.8, 98.4, now)["status"] == "unavailable"


def test_a_harbour_does_not_snap_into_a_closed_pocket():
    import numpy as np

    elevation = np.full((20, 20), -50.0)
    elevation[:, 1:3] = 10.0  # a wall: column 0 is a closed pocket
    grid = RouteGrid.build(elevation, np.linspace(0, 0.19, 20), np.linspace(0, 0.19, 20))
    cell, _ = grid.snap(0.10, 0.0, max_km=10)
    assert cell[1] >= 3

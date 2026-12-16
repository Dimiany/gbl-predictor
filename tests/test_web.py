"""Tests for the website package (src/web): bundling, payload safety, contact storage,
site modes (local / live / preview) and the scheduled cloud run."""

from __future__ import annotations

import base64
import csv
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from src import config as cfg
from src.web import build
from src.web.contact import ContactError, save_contact_message
from src.web.data import site_settings
from src.web.render import (
    JS_DIR,
    bundle_js,
    js_modules,
    json_payload,
    page_file,
    page_path,
    render_html,
    render_site,
    site_pages,
    slug,
)

ROOT = Path(__file__).resolve().parent.parent


def test_js_modules_load_core_first_and_app_last():
    names = [p.name for p in js_modules()]
    assert names[0] == "01-core.js"
    assert names[-1] == "90-app.js"
    assert names == sorted(names)


def test_bundle_is_one_strict_iife_containing_every_module():
    js = bundle_js()
    assert js.startswith("(() => {\n'use strict';")
    assert js.rstrip().endswith("})();")
    for p in js_modules():
        assert f"// ---- {p.name}" in js


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_bundled_js_is_valid_syntax(tmp_path: Path):
    # A syntax error anywhere would blank the whole site; catch it in CI.
    path = tmp_path / "bundle.js"
    path.write_text(bundle_js(), encoding="utf-8")
    result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_json_payload_cannot_close_the_script_tag():
    out = json_payload({"team": "</script><b>x"})
    assert "</script>" not in out
    assert json.loads(out.replace("<\\/", "</")) == {"team": "</script><b>x"}


def test_json_payload_rejects_nan():
    with pytest.raises(ValueError):
        json_payload({"x": float("nan")})


SITE_DATA = {"season": "2026/27", "games": [], "standings": [{"team": "PAOK"}, {"team": "AEK"}]}


def test_render_site_has_shared_files_and_one_page_per_address():
    files = render_site(SITE_DATA)
    assert "--brand-navy" in files["app.css"]
    assert "// ---- 90-app.js" in files["app.js"]
    assert files["data.js"].startswith("window.TIPOFF_DATA = {")
    for name in (
        "index.html",
        "standings.html",
        "predictions/history.html",
        "model/metrics.html",
        "teams/paok.html",
        "teams/aek/results.html",
        "404.html",
    ):
        assert name in files, name
        assert '<script src="/app.js" defer></script>' in files[name]
        assert "data-theme" not in files[name]  # the system theme until the visitor picks one


def test_english_edition_has_an_en_address_for_every_page_and_a_language_switch():
    files = render_site({**SITE_DATA, "site": {"mode": "live"}})
    english_pages = site_pages(SITE_DATA, lang="en")
    assert len(english_pages) == len(site_pages(SITE_DATA))
    assert all(page_file(page.path) in files for page in english_pages)

    history = files["en/predictions/history.html"]
    assert '<html lang="en"' in history
    assert '<script src="/data-en.js" defer></script>' in history
    assert 'href="/predictions/history"' in history
    assert 'href="/en/help"' in history
    assert 'content="en_US"' in history
    # Each language points search engines at the other (hreflang), Greek is the default.
    for code, path in (("el", "/predictions/history"), ("en", "/en/predictions/history")):
        assert f'<link rel="alternate" hreflang="{code}" href="{cfg.SITE_URL}{path}">' in history
    assert f'hreflang="x-default" href="{cfg.SITE_URL}/predictions/history"' in history

    assert 'class="lang-switch" href="/en"' in files["index.html"]
    assert 'class="lang-switch" href="/"' in files["en.html"]
    assert 'class="lang-switch" href="/en/standings"' in files["standings.html"]
    assert 'src="/flag-gb.svg"' in files["standings.html"]  # the flag of the language it opens
    assert 'src="/flag-gr.svg"' in files["en/standings.html"]
    assert cfg.SITE_SLOGAN_EN in files["data-en.js"]
    assert cfg.SITE_SLOGAN_EN not in files["data.js"]


def test_english_team_names_and_short_names_cover_real_teams():
    teams = set(pd.read_csv(ROOT / "data" / "team_logos.csv")["team"])

    def keys(file: str, const: str) -> set[str]:
        js = (JS_DIR / file).read_text(encoding="utf-8")
        body = re.search(rf"const {const} = \{{(.*?)\}};", js, re.S).group(1)
        return {a or b for a, b in re.findall(r"(?:'([^']+)'|(\w+)):", body)}

    assert set(cfg.TEAM_NAMES_EN) <= teams
    assert keys("11-predictions.js", "HISTORY_WINNER_SHORT_EN") == keys(
        "11-predictions.js", "HISTORY_WINNER_SHORT"
    )
    assert teams <= keys("11-predictions.js", "HISTORY_WINNER_SHORT_EN")


def test_language_switch_reloads_the_page():
    # The other language has its own data file, so the in-page router must not handle it.
    assert "a.hasAttribute('hreflang')" in bundle_js()


def test_every_address_is_unique_and_has_its_own_title():
    pages = site_pages(SITE_DATA)
    assert pages[0].path == "/"
    assert len({p.path for p in pages}) == len(pages)
    assert len({p.title for p in pages}) == len(pages)
    assert all(p.description for p in pages)
    files = render_site({**SITE_DATA, "site": {"mode": "live"}})
    page = files["teams/paok/schedule.html"]
    assert "<title>ΠΑΟΚ: πρόγραμμα αγώνων 2026/27 · TipOff</title>" in page
    assert f'<link rel="canonical" href="{cfg.SITE_URL}/teams/paok/schedule">' in page


def test_routes_reach_the_js():
    js = render_site(SITE_DATA)["data.js"]
    data = json.loads(js.removeprefix("window.TIPOFF_DATA = ").rstrip().rstrip(";"))
    meta = data["routes"]["meta"]
    assert meta["/standings"][0].startswith("Βαθμολογία")
    assert data["routes"]["pages"]["teams"] == "teams"


def test_every_page_has_crawlable_menu_heading_and_structured_data():
    files = render_site({**SITE_DATA, "site": {"mode": "live"}})
    home, team = files["index.html"], files["teams/paok/results.html"]
    for page in (home, team):
        assert '<a href="/standings" data-k="standings">Βαθμολογία</a>' in page
        assert page.count("<h1>") == 1
    assert '<a href="/teams" data-k="teams" class="active" aria-current="page">' in team
    assert "<h1>ΠΑΟΚ: αποτελέσματα 2026/27</h1>" in team

    def ld(page):
        block = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(
            1
        )
        return json.loads(block.replace("<\\/", "</"))

    assert {g["@type"] for g in ld(home)["@graph"]} == {"WebSite", "Organization"}
    en_home = ld(files["en.html"])["@graph"]
    assert {g["@type"] for g in en_home} == {"WebSite", "Organization"}
    assert en_home[0]["inLanguage"] == "en" and en_home[0]["url"] == f"{cfg.SITE_URL}/en"
    assert ' id="refresh"' in home and 'type="button" hidden title=' in home  # live: no flash
    trail = ld(team)["itemListElement"]
    assert [i["name"] for i in trail] == ["Αρχική", "Ομάδες", "ΠΑΟΚ", "Αποτελέσματα"]
    assert trail[-1]["item"] == f"{cfg.SITE_URL}/teams/paok/results"
    assert "application/ld+json" not in files["404.html"]


def test_page_path_and_slug():
    assert page_path("home") == "/"
    assert page_path("predictions", "next") == "/predictions"  # first tab = page address
    assert page_path("model", "how") == "/model/how-it-works"
    assert (
        page_path("team", "results", "AS Karditsas Iaponiki")
        == "/teams/as-karditsas-iaponiki/results"
    )
    assert slug("Vikos Falcons Ioanninon") == "vikos-falcons-ioanninon"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_slug_matches_python_slug():
    core = (JS_DIR / "01-core.js").read_text(encoding="utf-8")
    rule = re.search(r"^const slugOf = .*$", core, re.M).group(0)
    names = ["AS Karditsas Iaponiki", "Promitheas Vikos Cola", "PAOK", " Doxa  Lefkadas "]
    script = f"{rule}\nconsole.log(JSON.stringify({json.dumps(names)}.map(slugOf)));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [slug(n) for n in names]


def test_not_found_page_is_never_indexed():
    files = render_site({**SITE_DATA, "site": {"mode": "live"}})
    for name in ("404.html", "en/404.html"):
        assert 'name="robots" content="noindex' in files[name]
        assert 'rel="canonical"' not in files[name]
    assert '<html lang="en"' in files["en/404.html"] and "/data-en.js" in files["en/404.html"]
    # Firebase sends unknown /en addresses to the English page (rewrites only apply
    # when no file matches), on the live and the test site alike.
    hosting = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))["hosting"]
    for site in hosting:
        assert {"source": "/en/**", "destination": "/en/404.html"} in site["rewrites"]


def test_write_pages_drops_pages_from_an_earlier_build(tmp_path):
    (tmp_path / "teams").mkdir()
    (tmp_path / "teams" / "panionios.html").write_text("old", encoding="utf-8")
    (tmp_path / "og-card.jpg").write_bytes(b"keep")
    assert build.write_pages(tmp_path, {"index.html": "x", "teams/paok.html": "y"}) == 2
    assert not (tmp_path / "teams" / "panionios.html").exists()
    assert (tmp_path / "teams" / "paok.html").read_text(encoding="utf-8") == "y"
    assert (tmp_path / "og-card.jpg").exists()


def test_local_server_serves_clean_addresses_like_firebase(tmp_path, monkeypatch):
    import http.server
    import threading
    import urllib.error
    import urllib.request

    from src.web.server import Handler

    (tmp_path / "index.html").write_text("home", encoding="utf-8")
    (tmp_path / "teams").mkdir()
    (tmp_path / "teams" / "paok.html").write_text("paok", encoding="utf-8")
    (tmp_path / "404.html").write_text("lost", encoding="utf-8")
    (tmp_path / "en").mkdir()
    (tmp_path / "en" / "404.html").write_text("lost-en", encoding="utf-8")
    monkeypatch.setattr(cfg, "DASHBOARD_FILE", tmp_path / "index.html")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert urllib.request.urlopen(base + "/").read() == b"home"
        assert urllib.request.urlopen(base + "/teams/paok").read() == b"paok"
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(base + "/teams/nobody")
        assert err.value.code == 404 and err.value.read() == b"lost"
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(base + "/en/teams/nobody")
        assert err.value.code == 404 and err.value.read() == b"lost-en"
    finally:
        server.shutdown()
        server.server_close()


def test_save_contact_message_appends_rows_with_header(tmp_path: Path):
    path = tmp_path / "msgs.csv"
    save_contact_message(
        {
            "name": "Δημήτρης",
            "email": "d@example.com",
            "topic": "Πρόταση",
            "message": "γεια, σας\nνέα γραμμή",
        },
        path,
    )
    save_contact_message({"name": "Άλλος", "email": "a@example.gr", "message": "δεύτερο"}, path)
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["name"] for r in rows] == ["Δημήτρης", "Άλλος"]
    assert rows[0]["message"] == "γεια, σας\nνέα γραμμή"  # commas/newlines survive


def test_save_contact_message_requires_email_and_message(tmp_path: Path):
    assert (
        save_contact_message({"email": "a@b.gr", "message": "x"}, tmp_path / "m.csv")["name"] == ""
    )
    for payload in (
        {"name": "x", "email": "a@b.gr", "message": ""},
        {"name": "x", "message": "x"},
        {"name": "x", "email": "not-an-email", "message": "x"},
    ):
        with pytest.raises(ContactError):
            save_contact_message(payload, tmp_path / "m.csv")


def test_save_contact_message_truncates_long_fields(tmp_path: Path):
    row = save_contact_message(
        {"name": "n" * 500, "email": "a@b.gr", "message": "m" * 10_000}, tmp_path / "m.csv"
    )
    assert len(row["name"]) == 80
    assert len(row["message"]) == 4000


# ---------------------------------------------------------------- site modes


def test_csp_allows_only_our_own_script_files():
    page = render_html({"season": "2026/27", "games": []})
    assert "script-src 'self';" in page
    assert "default-src 'none'" in page
    # No inline code at all: the only inline <script> is JSON-LD data, never executed.
    assert re.search(r"<script(?![^>]*(src=|application/ld\+json))", page) is None


def test_cloudflare_analytics_only_on_the_live_site():
    def page(mode):
        return render_html({"season": "2026/27", "games": [], "site": {"mode": mode}})

    live = page("live")
    assert f'src="{cfg.CLOUDFLARE_BEACON_URL}"' not in live
    assert (
        f'data-url="{cfg.CLOUDFLARE_BEACON_URL}"' in live and cfg.CLOUDFLARE_ANALYTICS_TOKEN in live
    )
    assert "script-src 'self' https://static.cloudflareinsights.com;" in live
    assert "https://cloudflareinsights.com" in live
    for mode in ("preview", "local"):
        assert "cloudflareinsights" not in page(mode)


def test_only_preview_builds_are_noindex():
    def page(mode):
        return render_html({"season": "2026/27", "games": [], "site": {"mode": mode}})

    assert 'name="robots"' in page("preview")
    assert 'name="robots"' not in page("live")
    assert 'name="robots"' not in page("local")


def test_site_settings_local_never_exposes_firestore(monkeypatch):
    monkeypatch.setattr(cfg, "FIREBASE_PROJECT_ID", "p")
    monkeypatch.setattr(cfg, "FIREBASE_API_KEY", "k")
    assert site_settings("local")["firestore"] is None


def test_site_settings_preview_and_live_use_separate_collections(monkeypatch):
    monkeypatch.setattr(cfg, "FIREBASE_PROJECT_ID", "p")
    monkeypatch.setattr(cfg, "FIREBASE_API_KEY", "k")
    live, preview = site_settings("live")["firestore"], site_settings("preview")["firestore"]
    assert live == {"project": "p", "key": "k", "collection": "contact_messages"}
    assert preview["collection"] == "test_contact_messages"


def test_site_settings_rejects_unknown_mode():
    with pytest.raises(ValueError):
        site_settings("staging")


def test_firestore_rules_match_the_form():
    # The rules whitelist both collections and exactly the form's topics.
    rules = (ROOT / "firestore.rules").read_text(encoding="utf-8")
    for collection in cfg.CONTACT_COLLECTIONS.values():
        assert f"'{collection}'" in rules
    js = (JS_DIR / "17-contact.js").read_text(encoding="utf-8")
    js_topics = re.search(r"const TOPICS = \[(.*?)\];", js).group(1)
    rules_topics = re.search(r"m\.topic in \[(.*?)\]", rules).group(1)
    assert js_topics.replace(" ", "") == rules_topics.replace(" ", "")


def test_firebase_hosting_serves_the_built_dashboard():
    conf = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))
    sites = {h["site"]: h for h in conf["hosting"]}
    assert set(sites) == {"gbl-predictor", "gbl-predictor-test"}
    assert {h["public"] for h in sites.values()} == {cfg.DASHBOARD_FILE.parent.name}
    test_headers = {x["key"] for x in sites["gbl-predictor-test"]["headers"][0]["headers"]}
    assert "X-Robots-Tag" in test_headers  # the test site stays out of search engines
    assert conf["firestore"]["rules"] == "firestore.rules"


# ---------------------------------------------------------------- cloud run


D = pd.Timestamp


def test_sync_due_weekly_check_on_monday():
    assert build.sync_due(D("2026-10-12"), [], []) == "weekly check"  # a Monday


def test_sync_due_when_recent_results_are_expected():
    assert build.sync_due(D("2026-10-14"), [D("2026-10-11")], []) == "results due"
    # A game postponed long ago doesn't make every night sync.
    assert build.sync_due(D("2026-10-14"), [D("2026-10-01")], []) is None


def test_sync_due_before_an_unlogged_game_only():
    wed = D("2026-10-14")
    fri = D("2026-10-16")
    assert build.sync_due(wed, [fri], [fri]) == "upcoming game not logged yet"
    assert build.sync_due(wed, [fri], []) is None  # already logged
    assert build.sync_due(wed, [D("2026-10-20")], [D("2026-10-20")]) is None  # too far ahead


def test_local_refresh_pulls_instead_of_syncing_in_cloud_mode(monkeypatch):
    monkeypatch.setattr(cfg, "CLOUD_SYNC", True)
    assert build.local_refresh_kwargs() == {"sync": False, "log": False, "pull": True}
    monkeypatch.setattr(cfg, "CLOUD_SYNC", False)
    assert build.local_refresh_kwargs() == {"sync": True, "log": True, "pull": False}


def _fake_git(monkeypatch, branch="main", fail=()):
    """Stub git: ``fail`` lists sub-commands that fail (each entry fails once)."""
    calls, fail = [], list(fail)

    def fake_run(cmd, **kwargs):
        sub = cmd[1]
        calls.append(sub)
        if sub == "rev-parse":
            return subprocess.CompletedProcess(cmd, 0, branch + "\n", "")
        if sub in fail:
            fail.remove(sub)
            return subprocess.CompletedProcess(cmd, 1, "", f"fatal: {sub} failed")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(build.subprocess, "run", fake_run)
    return calls


def test_pull_latest_fetches_then_fast_forwards(monkeypatch):
    calls = _fake_git(monkeypatch)
    assert build.pull_latest() == "Pull: up to date with GitHub."
    assert calls == ["rev-parse", "fetch", "merge"]  # never a bare `git pull`


def test_pull_latest_retries_a_transient_failure(monkeypatch):
    calls = _fake_git(monkeypatch, fail=["fetch"])
    assert build.pull_latest() == "Pull: up to date with GitHub."
    assert calls == ["rev-parse", "fetch", "fetch", "merge"]


def test_pull_latest_reports_git_failure_without_raising(monkeypatch):
    _fake_git(monkeypatch, fail=["merge", "merge"])
    assert build.pull_latest() == "Pull: skipped — fatal: merge failed"


def test_pull_latest_leaves_feature_branches_alone(monkeypatch):
    calls = _fake_git(monkeypatch, branch="new-feature")
    assert "not 'main'" in build.pull_latest()
    assert calls == ["rev-parse"]


def test_overlays_inherit_the_theme():
    # Tooltip, toast and to-top read colour tokens defined on .viz-root; outside
    # it they render with a transparent background (text over the page).
    page = render_html({"season": "2026/27", "games": []})
    root_end = page.index("</body>")
    for overlay in ('id="tip"', 'id="toast"', 'id="to-top"'):
        assert page.index('<div class="viz-root">') < page.index(overlay) < root_end
        assert page.rindex("</div>", 0, root_end) > page.index(overlay)


# ---------------------------------------------------------------- crests


def _crest_tools():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "fetch_crests", ROOT / "scripts" / "fetch_crests.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_crop_to_crest_drops_a_sponsor_below_the_crest():
    from PIL import Image, ImageDraw

    tools = _crest_tools()
    img = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((20, 10, 180, 170), fill="orange")  # the crest
    draw.rectangle((40, 220, 160, 260), fill="red")  # sponsor, 50 px below
    assert tools.crop_to_crest(img).size == (161, 161)


def test_fit_in_circle_keeps_every_pixel_inside_the_round_frame():
    import numpy as np
    from PIL import Image, ImageDraw

    tools = _crest_tools()
    shield = Image.new("RGBA", (120, 160), (0, 0, 0, 0))
    ImageDraw.Draw(shield).rectangle((0, 0, 119, 159), fill="black")  # worst case: sharp corners
    out = tools.fit_in_circle(shield, 192)
    ys, xs = np.nonzero(np.asarray(out)[:, :, 3] > 8)
    assert out.size == (192, 192)
    assert np.sqrt((xs - 95.5) ** 2 + (ys - 95.5) ** 2).max() <= 96


def test_every_crest_source_has_a_crop_rule():
    import pandas as pd

    sources = pd.read_csv(cfg.CREST_SOURCES_CSV)
    assert set(sources["crop"]) <= {"sponsor", "none"}
    assert sources["team"].is_unique


def test_page_links_favicon_and_touch_icon_files(tmp_path):
    page = render_html({"season": "2026/27", "games": []})
    assert '<link rel="icon" type="image/svg+xml" href="/favicon.svg">' in page
    assert '<link rel="apple-touch-icon" href="/apple-touch-icon.png">' in page
    assert "img-src 'self' data:" in page  # own files + inlined fallback crests
    build.write_site_files(tmp_path, mode="live")
    for name in (
        "favicon.svg",
        "favicon.ico",
        "apple-touch-icon.png",
        "flag-gr.svg",
        "flag-gb.svg",
    ):
        assert (tmp_path / name).stat().st_size > 100, name
    for name in ("icon-192.png", "icon-512.png"):
        assert (tmp_path / name).stat().st_size > 1000, name


def test_installable_app_files_and_offline_worker():
    files = render_site({**SITE_DATA, "site": {"mode": "live"}})
    manifest = json.loads(files["manifest.json"])
    assert manifest["short_name"] == cfg.SITE_NAME and manifest["display"] == "standalone"
    assert {i["src"] for i in manifest["icons"]} >= {"/icon-192.png", "/icon-512.png"}
    assert '<link rel="manifest" href="/manifest.json">' in files["index.html"]
    assert "manifest-src 'self'" in files["index.html"]
    sw = files["sw.js"]
    assert "startsWith('/api/')" in sw  # the desktop Refresh / contact API is never cached
    assert "'/data.js'" in sw and "'/data-en.js'" in sw
    # The cache name follows the code and the data, so an update replaces the old copy.
    other = render_site({**SITE_DATA, "season": "2027/28", "site": {"mode": "live"}})
    assert re.search(r"tipoff-[0-9a-f]{10}", sw) and other["sw.js"] != sw
    # Registered on the public site only.
    assert "navigator.serviceWorker.register('/sw.js')" in files["app.js"]
    assert "PUBLIC && location.protocol === 'https:'" in files["app.js"]


def test_standings_has_a_projections_tab_in_both_languages():
    files = render_site({**SITE_DATA, "site": {"mode": "live"}})
    assert "standings/projections.html" in files and "en/standings/projections.html" in files
    page = files["standings/projections.html"]
    assert "<h1>Πιθανότητες σεζόν 2026/27: τίτλος, πλέι-οφ, υποβιβασμός</h1>" in page
    assert page_path("standings", "projections") == "/standings/projections"
    assert page_path("standings", "table") == "/standings"


def test_site_uses_the_brand_name_everywhere():
    page = render_html({"season": "2026/27", "games": []})
    assert f"<title>{cfg.SITE_NAME} · {cfg.SITE_TAGLINE}</title>" in page
    assert f"<b>{cfg.SITE_NAME}</b>" in page  # header
    assert "GBL Predictor" not in page  # the old name, gone from page text and scripts


def test_share_card_meta_points_at_the_public_site():
    page = render_html({"season": "2026/27", "games": [], "site": {"mode": "live"}})
    assert f'<meta property="og:image" content="{cfg.SITE_URL}/{cfg.SHARE_CARD_FILE}">' in page
    assert '<meta name="twitter:card" content="summary_large_image">' in page
    assert f'<link rel="canonical" href="{cfg.SITE_URL}/">' in page
    preview = render_html({"season": "2026/27", "games": [], "site": {"mode": "preview"}})
    assert 'rel="canonical"' not in preview  # only the live site claims the address


def test_site_files_invite_crawlers_only_on_live(tmp_path):
    build.write_site_files(tmp_path, mode="live")
    assert (tmp_path / cfg.SHARE_CARD_FILE).stat().st_size > 10_000
    assert f"Sitemap: {cfg.SITE_URL}/sitemap.xml" in (tmp_path / "robots.txt").read_text()
    assert f"<loc>{cfg.SITE_URL}/</loc>" in (tmp_path / "sitemap.xml").read_text()
    assert (tmp_path / "crests" / "paok.webp").exists()  # crests are files, not inlined
    build.write_site_files(tmp_path, mode="live", paths=["/", "/standings"])
    assert f"<loc>{cfg.SITE_URL}/standings</loc>" in (tmp_path / "sitemap.xml").read_text()
    build.write_site_files(tmp_path, mode="preview")
    assert "Disallow: /" in (tmp_path / "robots.txt").read_text()


def test_old_addresses_redirect_to_real_pages():
    # The first public addresses (06/10/2026) were greeklish; links to them must keep working.
    sites = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))["hosting"]
    paths = {p.path for p in site_pages(SITE_DATA)}
    for site in sites:
        redirects = site["redirects"]
        assert {r["type"] for r in redirects} == {301}
        for r in redirects:
            assert r["destination"].replace(":team", "paok") in paths, r
            assert r["source"].replace(":team", "paok") not in paths, r
    assert sites[0]["redirects"] == sites[1]["redirects"]  # test site behaves like live


def test_greek_team_names_cover_every_team():
    teams = set(pd.read_csv(ROOT / "data" / "team_logos.csv")["team"])
    assert teams <= set(cfg.TEAM_NAMES_EL)
    assert cfg.team_name("PAOK") == "ΠΑΟΚ"
    assert cfg.team_name("Unknown FC") == "Unknown FC"
    files = render_site(SITE_DATA)
    assert '"Ολυμπιακός"' in files["data.js"]
    assert '"Ολυμπιακός"' not in files["data-en.js"]


def test_overdue_fixtures_flags_games_whose_result_never_arrived(tmp_path):
    csv = tmp_path / "upcoming.csv"
    csv.write_text(
        "fixture_date,fixture_time,matchday,home_team,away_team\n"
        "20/11/2026,17:00,,PAOK,AEK\n"
        "27/11/2026,17:00,,Aris,Iraklis\n"
        "05/12/2026,17:00,,Mykonos,Maroussi\n",
        encoding="utf-8",
    )
    today = pd.Timestamp("2026-11-29")
    assert build.overdue_fixtures(today, csv) == ["20/11/2026 PAOK - AEK"]
    assert build.overdue_fixtures(pd.Timestamp("2026-11-22"), csv) == []


def test_bundle_touches_storage_only_through_the_safe_wrapper():
    # Blocked storage must never leave the page empty (bug hunt #12).
    js = bundle_js()
    wrapper = js.split("const store = (() => {", 1)[1].split("})();", 1)[0]
    assert js.count("localStorage.") == wrapper.count("localStorage.") == 3


def test_update_site_renders_the_log_it_just_wrote(tmp_path, monkeypatch):
    # Bug hunt #2: the history must include the round logged in the same run.
    from types import SimpleNamespace

    log: list = []
    rendered: dict = {}
    upcoming = SimpleNamespace(date="05/12/2099", time="17:00")
    model = tmp_path / "model.joblib"
    model.write_bytes(b"x")
    monkeypatch.setattr(cfg, "MODEL_FILE", model)
    monkeypatch.setattr(cfg, "DASHBOARD_FILE", tmp_path / "site" / "index.html")
    monkeypatch.setattr(build.PredictorBundle, "load", staticmethod(lambda: object()))
    monkeypatch.setattr(build, "build_dashboard", lambda bundle: ({"log": list(log)}, [upcoming]))
    monkeypatch.setattr(
        build, "append_predictions", lambda preds, overwrite=True: log.extend(preds)
    )
    monkeypatch.setattr(build, "render_site", lambda data: rendered.update(data) or {})
    monkeypatch.setattr(build, "site_pages", lambda data, lang="el": [])
    monkeypatch.setattr(build, "write_site_files", lambda *a, **k: None)
    build.update_site(sync=False, log=True)
    assert rendered["log"] == [upcoming]


def test_match_pages_have_their_own_address_title_and_sports_event():
    from src.web.render import match_path

    played = {
        "d": "2026-11-22",
        "s": "2026/27",
        "home": "PAOK",
        "away": "AEK",
        "hs": 85,
        "as": 80,
        "pick": {"phs": 82, "pas": 75, "p": 0.7, "w": "PAOK", "v": "t", "src": "log"},
    }
    older = {**played, "d": "2025-11-22", "s": "2025/26"}
    nxt = {
        "d": "2026-12-05",
        "t": "16:00",
        "home": "AEK",
        "away": "PAOK",
        "phs": 80,
        "pas": 84,
        "p": 0.125,
        "w": "PAOK",
    }
    data = {**SITE_DATA, "site": {"mode": "live"}, "games": [played, older], "next": [nxt]}
    files = render_site(data)
    page = files["matches/2026-12-05-aek-paok.html"]
    assert "<title>ΑΕΚ – ΠΑΟΚ: πρόβλεψη 05/12/2026 · TipOff</title>" in page
    assert "φαβορί ΠΑΟΚ με 88%" in page  # same rounding as the cards (never 87%)
    assert '"@type": "SportsEvent"' in page and '"startDate": "2026-12-05T16:00:00+02:00"' in page
    assert "ΠΑΟΚ – ΑΕΚ 85–80" in files["matches/2026-11-22-paok-aek.html"]
    assert "en/matches/2026-12-05-aek-paok.html" in files
    assert "matches/2025-11-22-paok-aek.html" not in files  # older seasons: no page
    assert match_path("2026-12-05", "AEK", "PAOK", "en") == "/en/matches/2026-12-05-aek-paok"


def test_match_pages_share_their_own_image(tmp_path):
    from PIL import Image

    from src.web.cards import write_match_cards

    nxt = {
        "d": "2026-12-05",
        "t": "16:00",
        "home": "AEK",
        "away": "PAOK",
        "phs": 80,
        "pas": 84,
        "p": 0.125,
        "w": "PAOK",
    }
    data = {**SITE_DATA, "site": {"mode": "live"}, "games": [], "next": [nxt]}
    page = render_site(data)["matches/2026-12-05-aek-paok.html"]
    assert f'content="{cfg.SITE_URL}/og/matches/2026-12-05-aek-paok.jpg?v=' in page
    assert f'content="{cfg.SITE_URL}/{cfg.SHARE_CARD_FILE}"' in render_site(data)["standings.html"]
    assert write_match_cards(tmp_path, data) == 2  # Greek + English
    with Image.open(tmp_path / "og" / "en" / "matches" / "2026-12-05-aek-paok.jpg") as img:
        assert img.size == (1200, 630)


SEO_DATA = {
    "season": "2026/27",
    "last_game": "2026-11-22",
    "standings": [
        {
            "team": "PAOK",
            "gp": 1,
            "w": 1,
            "l": 0,
            "pf": 90,
            "pa": 80,
            "diff": 10,
            "elo": 1600,
            "pos": 1,
            "form": ["W"],
        },
        {
            "team": "AEK",
            "gp": 1,
            "w": 0,
            "l": 1,
            "pf": 80,
            "pa": 90,
            "diff": -10,
            "elo": 1500,
            "pos": 2,
            "form": ["L"],
        },
    ],
    "games": [
        {
            "d": "2026-11-22",
            "s": "2026/27",
            "home": "PAOK",
            "away": "AEK",
            "hs": 90,
            "as": 80,
            "pick": {"phs": 85, "pas": 80, "p": 0.7, "w": "PAOK"},
        },
    ],
    "next": [
        {
            "d": "2026-12-05",
            "t": "16:00",
            "home": "AEK",
            "away": "PAOK",
            "phs": 80,
            "pas": 84,
            "p": 0.4,
            "w": "PAOK",
        },
    ],
    "upcoming": [{"d": "2026-12-05", "t": "16:00", "home": "AEK", "away": "PAOK"}],
    "log": [
        {
            "d": "2026-12-05",
            "home": "AEK",
            "away": "PAOK",
            "phs": 80,
            "pas": 84,
            "p": 0.4,
            "w": "PAOK",
            "at": "2026-11-29 19:51:19",
            "retro": False,
            "ahs": None,
        }
    ],
    "logos": {"PAOK": "/crests/paok.webp"},
}


def test_pages_carry_their_content_in_the_html():
    # Crawlers read the facts without running the JS, and reach every match page by links.
    from src.web.render import page_content

    team = page_content(SEO_DATA, "/teams/paok")
    assert "1 νίκη, 0 ήττες" in team
    assert 'href="/matches/2026-11-22-paok-aek"' in team  # played game
    assert 'href="/matches/2026-12-05-aek-paok"' in team  # next round
    standings = page_content(SEO_DATA, "/en/standings", "en")
    assert 'href="/en/teams/paok"' in standings and "<table>" in standings
    match = page_content(SEO_DATA, "/matches/2026-11-22-paok-aek")
    assert "Αποτέλεσμα: ΠΑΟΚ 90–80 ΑΕΚ. Πρόβλεψη TipOff: 85–80 (σωστός νικητής)." in match
    assert "Γήπεδο: PAOK Sports Arena, Πυλαία, Θεσσαλονίκη." in match
    assert "Έδρα: PAOK Sports Arena, Πυλαία, Θεσσαλονίκη." in team
    assert page_content(SEO_DATA, "/about") == ""
    assert page_content({"season": "2026/27"}, "/teams/nobody") == ""
    page = render_html(SEO_DATA)
    assert "<h2>Βαθμολογία 2026/27</h2>" in page  # the home page carries the table


def test_team_and_match_pages_describe_teams_for_search():
    pages = {p.path: p for p in site_pages(SEO_DATA)}
    assert pages["/teams/paok"].ld["@type"] == "SportsTeam"
    assert pages["/teams/paok"].ld["logo"] == f"{cfg.SITE_URL}/crests/paok.webp"
    event = pages["/matches/2026-11-22-paok-aek"].ld
    assert event["homeTeam"]["url"] == f"{cfg.SITE_URL}/teams/paok"
    # Search Console 08/12/2026: location + startDate required on every Event it finds.
    assert event["location"]["name"] == "PAOK Sports Arena"
    assert event["location"]["address"]["addressLocality"] == "Πυλαία, Θεσσαλονίκη"
    assert event["location"]["address"]["addressCountry"] == "GR"
    assert event["startDate"] and event["endDate"]
    assert "superEvent" not in event  # a nested Event would need its own date and place
    assert event["organizer"]["name"] == "Greek Basketball League"
    assert event["performer"] == [event["homeTeam"], event["awayTeam"]]


def test_every_venue_has_both_languages_and_a_known_team():
    from src.web.render import match_page

    for team, venue in cfg.TEAM_VENUES.items():
        assert team in cfg.TEAM_NAMES_EL, team  # canonical name, exact
        assert set(venue) == {"el", "en"} and all(all(v) for v in venue.values()), team
    m = {"d": "2026-12-05", "t": "", "home": "Nobody", "away": "PAOK", "played": False}
    m["pick"] = {"w": "PAOK", "phs": 70, "pas": 80, "p": 0.3}
    place = match_page(m, "Greek Basketball League", "en").ld["location"]
    assert place["name"] == "Nobody home court" and "addressLocality" not in place["address"]


def test_sitemap_dates_only_what_changed(tmp_path):
    from src.web.render import page_lastmods

    paths = [p.path for p in site_pages(SEO_DATA)]
    dates = page_lastmods(SEO_DATA, paths)
    assert dates["/matches/2026-11-22-paok-aek"] == "2026-11-22"
    assert dates["/matches/2026-12-05-aek-paok"] == "2026-11-29"  # the prediction was logged
    assert dates["/standings"] == "2026-11-22"
    assert "/about" not in dates  # fixed text: no made-up date
    build.write_site_files(
        tmp_path, mode="live", paths=["/", "/about"], lastmod={"/": "2026-11-29"}
    )
    sitemap = (tmp_path / "sitemap.xml").read_text()
    assert f"<loc>{cfg.SITE_URL}/</loc><lastmod>2026-11-29</lastmod>" in sitemap
    assert f"<loc>{cfg.SITE_URL}/about</loc></url>" in sitemap


def test_venues_reach_the_page_data_in_each_language():
    from src.web.render import venue_names

    assert venue_names("el")["PAOK"] == "PAOK Sports Arena, Πυλαία, Θεσσαλονίκη"
    assert venue_names("en")["Iraklis"] == "Ivanofeio Sports Arena, Thessaloniki"
    assert set(venue_names("el")) == set(cfg.TEAM_VENUES)

"""HTML rendering: one page per address, plus the shared CSS, JavaScript and data.

Every page, tab and team has its own address (``/standings``,
``/teams/paok/results``) and its own small HTML file with its own title,
description and canonical link, so search engines index each one. The pages
share ``app.css``, ``app.js`` and ``data.js``, which the browser caches.

The JavaScript lives in ``assets/js/*.js``, one file per concern, loaded in
file-name order (``01-core`` → ``90-app``) and concatenated into a single
strict-mode IIFE. No build tool, no CDN. The pages need a web server (Firebase
Hosting, or scripts/serve.py on the desktop): they link the shared files by
absolute path.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from src import config as cfg

ASSETS_DIR = Path(__file__).with_name("assets")
JS_DIR = ASSETS_DIR / "js"


def js_modules() -> list[Path]:
    """The JavaScript modules in load order (numeric file-name prefix)."""
    return sorted(JS_DIR.glob("*.js"))


def bundle_js() -> str:
    """Concatenate every module into one IIFE so they share a private scope."""
    parts = [f"// ---- {p.name}\n{p.read_text(encoding='utf-8')}" for p in js_modules()]
    return "(() => {\n'use strict';\n" + "\n".join(parts) + "\n})();\n"


def bundle_css() -> str:
    return (ASSETS_DIR / "app.css").read_text(encoding="utf-8")


def json_payload(data: dict) -> str:
    """Serialise data for data.js.

    ``allow_nan=False`` fails loudly instead of emitting NaN (invalid JSON), and
    escaping ``</`` stops a team name from ever closing a script tag.
    """
    return json.dumps(data, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")


#: Icons served as files next to the pages (build.write_site_files copies them):
#: name in dashboard/ -> file in assets/. favicon.ico is what crawlers ask for.
ICON_FILES = {
    "favicon.svg": "favicon.svg",
    "apple-touch-icon.png": "apple-touch-icon.png",
    "favicon.ico": "tipoff.ico",
    # Language switch: the flag of the language the link opens (UK flag for English).
    "flag-gr.svg": "flag-gr.svg",
    "flag-gb.svg": "flag-gb.svg",
    # Installable app (manifest.json icons).
    "icon-192.png": "icon-192.png",
    "icon-512.png": "icon-512.png",
}


def icon_links() -> str:
    """Favicon (SVG, every modern browser and Google's results) + touch icon
    (PNG, phone home screens)."""
    return "\n".join(
        [
            '<link rel="icon" type="image/svg+xml" href="/favicon.svg">',
            '<link rel="icon" href="/favicon.ico" sizes="any">',
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
            '<link rel="manifest" href="/manifest.json">',
            '<meta name="theme-color" content="#0b1647">',
        ]
    )


def content_security_policy(mode: str | None = None) -> str:
    """CSP for every page: only our own files (app.js, data.js) may run.

    There is no inline script, so no hash to keep in sync. Inline style
    attributes are used by the DOM builders, hence ``'unsafe-inline'`` for styles
    only. Network access is limited to this origin (the local Refresh/contact
    API) and Firestore (the public form). The live site alone also loads the
    Cloudflare Web Analytics beacon, which reports to cloudflareinsights.com.
    """
    analytics = mode == "live" and bool(cfg.CLOUDFLARE_ANALYTICS_TOKEN)
    script = "script-src 'self'" + (" https://static.cloudflareinsights.com" if analytics else "")
    connect = "connect-src 'self' https://firestore.googleapis.com" + (
        " https://cloudflareinsights.com" if analytics else ""
    )
    return "; ".join(
        [
            "default-src 'none'",
            script,
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data:",
            "font-src 'self'",
            connect,
            "manifest-src 'self'",
            "worker-src 'self'",
            "base-uri 'none'",
            "form-action 'none'",
        ]
    )


# ---------------------------------------------------------------- page addresses

#: Page key (``pages.<key>`` in the JS) -> address. English terms; an English edition
#: of the site will live under /en/ with the same addresses.
PAGE_SLUGS: dict[str, str] = {
    "home": "",
    "predictions": "predictions",
    "standings": "standings",
    "teams": "teams",
    "schedule": "schedule",
    "model": "model",
    "about": "about",
    "contact": "contact",
    "privacy": "privacy",
    "terms": "terms",
    "help": "help",
    # One page per game: /matches/2026-12-05-paok-promitheas-vikos-cola (no index page).
    "matches": "matches",
}
#: Tab key -> address per tab group. The first tab lives at the page's own address.
TAB_SLUGS: dict[str, dict[str, str]] = {
    "predictions": {"next": "", "history": "history", "hits": "hall-of-fame", "all": "games"},
    "standings": {"table": "", "projections": "projections"},
    "model": {"performance": "", "metrics": "metrics", "how": "how-it-works"},
    "team": {"overview": "", "results": "results", "schedule": "schedule"},
}
NOT_FOUND_FILE = "404.html"  # Firebase Hosting serves it for any unknown address
NOT_FOUND_PATH = "/404"
# English visitors on a missing /en address get an English page: firebase.json rewrites
# /en/** (only when no file matches) to it, and the local server does the same.
EN_NOT_FOUND_FILE = "en/404.html"
EN_NOT_FOUND_PATH = "/en/404"

#: The main menu, in order. Rendered into every page's HTML (crawlable links) and
#: reused by the JS (header menu, phone menu sheet).
NAV_PAGES: list[tuple[str, str]] = [
    ("home", "Αρχική"),
    ("predictions", "Προβλέψεις"),
    ("standings", "Βαθμολογία"),
    ("teams", "Ομάδες"),
    ("schedule", "Πρόγραμμα"),
    ("model", "Μοντέλο"),
    ("about", "Σχετικά"),
    ("contact", "Επικοινωνία"),
]
PAGE_LABELS: dict[str, str] = {
    **dict(NAV_PAGES),
    "help": "Οδηγίες",
    "privacy": "Πολιτική Απορρήτου",
    "terms": "Όροι Χρήσης",
}
#: Short names of the tabs that have their own address (breadcrumbs).
TAB_LABELS: dict[str, dict[str, str]] = {
    "predictions": {"history": "Ιστορικό", "hits": "Επιτυχίες", "all": "Όλοι οι αγώνες"},
    "standings": {"projections": "Πιθανότητες σεζόν"},
    "model": {"metrics": "Οδηγός δεικτών", "how": "Πώς δουλεύει"},
    "team": {"results": "Αποτελέσματα", "schedule": "Πρόγραμμα"},
}
EN_NAV_PAGES: list[tuple[str, str]] = [
    ("home", "Home"),
    ("predictions", "Predictions"),
    ("standings", "Standings"),
    ("teams", "Teams"),
    ("schedule", "Schedule"),
    ("model", "Model"),
    ("about", "About"),
    ("contact", "Contact"),
]
EN_PAGE_LABELS: dict[str, str] = {
    **dict(EN_NAV_PAGES),
    "help": "Help",
    "privacy": "Privacy Policy",
    "terms": "Terms of Use",
}
EN_TAB_LABELS: dict[str, dict[str, str]] = {
    "predictions": {"history": "History", "hits": "Strong favourites that won", "all": "All games"},
    "standings": {"projections": "Season projections"},
    "model": {"metrics": "Metrics guide", "how": "How it works"},
    "team": {"results": "Results", "schedule": "Schedule"},
}


def slug(name: str) -> str:
    """Team name -> address part: "AS Karditsas Iaponiki" -> "as-karditsas-iaponiki".

    The JS uses the same rule (``slugOf`` in 01-core.js).
    """
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def page_path(page: str, tab: str | None = None, team: str | None = None, lang: str = "el") -> str:
    """Address of a page, optionally under the English ``/en`` prefix."""
    parts = [PAGE_SLUGS["teams"], slug(team)] if team else [PAGE_SLUGS[page]]
    if tab:
        parts.append(TAB_SLUGS["team" if team else page][tab])
    if lang == "en":
        parts.insert(0, "en")
    return "/" + "/".join(p for p in parts if p)


def match_slug(date: str, home: str, away: str) -> str:
    """ISO date + both teams: "2026-12-05-paok-promitheas-vikos-cola" (JS: matchSlug)."""
    return f"{date}-{slug(home)}-{slug(away)}"


def match_path(date: str, home: str, away: str, lang: str = "el") -> str:
    address = f"/{PAGE_SLUGS['matches']}/{match_slug(date, home, away)}"
    return "/en" + address if lang == "en" else address


def season_matches(data: dict) -> list[dict]:
    """The games that get their own page: this season's played games and the next round.

    Same rule as MATCHES in 01-core.js. Each item: d, home, away, t, played, and the
    score (hs/as) and the model's pick when there is one.
    """
    season = data.get("season")
    out = [{**g, "t": "", "played": True} for g in data.get("games", []) if g.get("s") == season]
    out += [
        {
            "d": p["d"],
            "t": p.get("t") or "",
            "home": p["home"],
            "away": p["away"],
            "pick": p,
            "played": False,
        }
        for p in data.get("next", [])
    ]
    return out


def match_card_file(m: dict, lang: str = "el") -> str:
    """Where a match's share image is written: "og/matches/<slug>.jpg" (+ "og/en/...")."""
    return f"og{match_path(m['d'], m['home'], m['away'], lang)}.jpg"


def _card_version(m: dict) -> str:
    """Changes when the card's content does, so link previews don't keep a stale image."""
    pick = m.get("pick") or {}
    key = "|".join(
        str(x) for x in (m.get("hs"), m.get("as"), pick.get("phs"), pick.get("pas"), pick.get("p"))
    )
    return hashlib.sha1(key.encode()).hexdigest()[:8]


def _fav_pct(p: float) -> int:
    """The favourite's whole percentage, rounded half up and never 100 (JS: pctProb)."""
    return max(1, min(99, int(max(p, 1 - p) * 100 + 0.5)))


def match_page(m: dict, league: str, lang: str = "el", data: dict | None = None) -> Page:
    """Title, description and SportsEvent data of one match page."""
    home, away = cfg.team_name(m["home"], lang), cfg.team_name(m["away"], lang)
    day = f"{m['d'][8:10]}/{m['d'][5:7]}/{m['d'][:4]}"
    pick = m.get("pick")
    en = lang == "en"
    if m["played"]:
        score = f"{m['hs']}–{m['as']}"
        title = (
            f"{home} – {away} {score}: result and prediction ({day})"
            if en
            else f"{home} – {away} {score}: αποτέλεσμα και πρόβλεψη ({day})"
        )
        description = f"{home} – {away} {score} ({day}), {league}."
        if pick:
            winner = m["home"] if m["hs"] > m["as"] else m["away"]
            right = pick["w"] == winner
            if en:
                description += (
                    f" The TipOff prediction was {pick['phs']}–{pick['pas']}"
                    f" ({'right' if right else 'wrong'} winner)."
                )
            else:
                description += (
                    f" Η πρόβλεψη του TipOff ήταν {pick['phs']}–{pick['pas']}"
                    f" ({'σωστός' if right else 'λάθος'} νικητής)."
                )
    else:
        fav = cfg.team_name(pick["w"], lang)
        title = (
            f"{home} – {away}: prediction for {day}" if en else f"{home} – {away}: πρόβλεψη {day}"
        )
        description = (
            f"TipOff prediction for {home} – {away} ({day}): {pick['phs']}–{pick['pas']},"
            f" {fav} favourite at {_fav_pct(pick['p'])}%. {league}."
            if en
            else f"Πρόβλεψη TipOff για {home} – {away} ({day}): {pick['phs']}–{pick['pas']},"
            f" φαβορί {fav} με {_fav_pct(pick['p'])}%. {league}."
        )
    start = pd.Timestamp(f"{m['d']} {m['t'] or '00:00'}").tz_localize(cfg.SITE_TIMEZONE)
    image = f"{match_card_file(m, lang)}?v={_card_version(m)}"
    event = {
        "@type": "SportsEvent",
        "name": f"{home} – {away}",
        "description": description,
        "sport": "Basketball",
        "startDate": start.isoformat() if m["t"] else m["d"],
        # A basketball game lasts about two hours; without a tip-off time, the day itself.
        "endDate": (start + pd.Timedelta(hours=2)).isoformat() if m["t"] else m["d"],
        "eventStatus": "https://schema.org/EventScheduled",
        "image": f"{cfg.SITE_URL}/{image}",
        "homeTeam": team_ld(m["home"], data or {}, lang),
        "awayTeam": team_ld(m["away"], data or {}, lang),
        # The league as organizer, not as a nested SportsEvent: Google validates every
        # Event it finds, and a season has no single date or place (Search Console, 08/12).
        "organizer": {"@type": "SportsOrganization", "name": "Greek Basketball League"},
        "url": cfg.SITE_URL + match_path(m["d"], m["home"], m["away"], lang),
    }
    event["performer"] = [event["homeTeam"], event["awayTeam"]]
    # Google requires a location: the confirmed arena (TEAM_VENUES), else the home court.
    venue = cfg.TEAM_VENUES.get(m["home"], {}).get(lang)
    court = venue[0] if venue else (f"{home} home court" if en else f"Γήπεδο {home}")
    address = {"@type": "PostalAddress", "addressCountry": "GR"}
    if venue:
        address["addressLocality"] = venue[1]
    event["location"] = {"@type": "Place", "name": court, "address": address}
    return Page(
        match_path(m["d"], m["home"], m["away"], lang),
        f"{title} · {cfg.SITE_NAME}",
        description,
        ld=event,
        image=image,
    )


def _abs(path: str) -> str:
    return cfg.SITE_URL + ("/" if path == "/" else path)


def team_ld(team: str, data: dict, lang: str = "el") -> dict:
    """schema.org SportsTeam of one team (its page, and both sides of a match)."""
    out = {
        "@type": "SportsTeam",
        "name": cfg.team_name(team, lang),
        "sport": "Basketball",
        "url": _abs(page_path("team", team=team, lang=lang)),
    }
    logo = data.get("logos", {}).get(team, "")
    if logo.startswith("/"):
        out["logo"] = cfg.SITE_URL + logo
    return out


def venue_names(lang: str = "el") -> dict[str, str]:
    """Team -> "arena, town" in the page's language (config.TEAM_VENUES), for the JS."""
    return {t: ", ".join(v[lang]) for t, v in cfg.TEAM_VENUES.items() if lang in v}


def match_labels(data: dict, lang: str = "el") -> dict[str, str]:
    """Match address -> "ΠΑΟΚ – ΑΕΚ", for the breadcrumbs."""
    return {
        match_path(m["d"], m["home"], m["away"], lang): (
            f"{cfg.team_name(m['home'], lang)} – {cfg.team_name(m['away'], lang)}"
        )
        for m in season_matches(data)
    }


def page_file(path: str) -> str:
    """Address -> file in dashboard/ (Firebase cleanUrls serves x.html at /x)."""
    return "index.html" if path == "/" else path.strip("/") + ".html"


def address_labels(teams: list[str], lang: str = "el") -> dict[str, str]:
    """Address -> short name ("/teams/paok" -> "PAOK"), for breadcrumbs."""
    page_labels = EN_PAGE_LABELS if lang == "en" else PAGE_LABELS
    tab_labels = EN_TAB_LABELS if lang == "en" else TAB_LABELS
    labels = {page_path(k, lang=lang): v for k, v in page_labels.items()}
    for group in ("predictions", "standings", "model"):
        labels |= {page_path(group, t, lang=lang): v for t, v in tab_labels[group].items()}
    for team in teams:
        labels[page_path("team", team=team, lang=lang)] = cfg.team_name(team, lang)
        labels |= {page_path("team", t, team, lang=lang): v for t, v in tab_labels["team"].items()}
    return labels


def breadcrumbs(path: str, labels: dict[str, str], lang: str = "el") -> list[tuple[str, str]]:
    """[(address, name), ...] from the home page down to ``path``; empty for home."""
    home = "/en" if lang == "en" else "/"
    if path == home:
        return []
    parts = path.strip("/").split("/")
    trail = [(home, (EN_PAGE_LABELS if lang == "en" else PAGE_LABELS)["home"])]
    start = 2 if lang == "en" else 1
    for i in range(start, len(parts) + 1):
        sub = "/" + "/".join(parts[:i])
        if sub in labels:
            trail.append((sub, labels[sub]))
    return trail


@dataclass(frozen=True)
class Page:
    path: str
    title: str  # the full <title>
    description: str
    # Extra schema.org object for the page (a match's SportsEvent), next to the breadcrumbs.
    ld: dict | None = None
    # Share image (path under the site root, may carry ?v=); None = the generic og-card.jpg.
    image: str | None = None


def site_pages(data: dict, lang: str = "el") -> list[Page]:
    """Every address the site has, with its title and description: for each
    page's <head>, the sitemap, and the JS (which updates them on navigation).
    The home page comes first."""
    name, tagline = cfg.SITE_NAME, cfg.SITE_TAGLINE
    season = data.get("season", "")
    league = f"Greek Basketball League {season}".strip()
    teams = [r["team"] for r in data.get("standings", [])]

    def page(path: str, title: str, description: str) -> Page:
        return Page(path, f"{title.strip()} · {name}", description)

    pages = [
        Page(
            "/",
            f"{name} · {tagline}",
            f"{cfg.SITE_SLOGAN} Προβλέψεις σκορ, πιθανότητες νίκης, βαθμολογία "
            f"και στατιστικά για τη {league}.",
        ),
        page(
            page_path("predictions"),
            "Προβλέψεις αγώνων Basket League",
            "Πρόβλεψη σκορ και πιθανότητας νίκης για κάθε αγώνα της επόμενης "
            f"αγωνιστικής της {league}, καταγεγραμμένη πριν από το τζάμπολ.",
        ),
        page(
            page_path("predictions", "history"),
            "Ιστορικό προβλέψεων",
            "Κάθε πρόβλεψη του μοντέλου δίπλα στο τελικό αποτέλεσμα, με φίλτρα "
            "ανά σεζόν, ομάδα, αποτέλεσμα και μοντέλο.",
        ),
        page(
            page_path("predictions", "hits"),
            "Μεγάλα φαβορί που κέρδισαν",
            "Αγώνες όπου το φαβορί είχε 80% και πάνω, και κέρδισε.",
        ),
        page(
            page_path("predictions", "all"),
            "Όλοι οι αγώνες: πρόβλεψη και αποτέλεσμα",
            f"Όλοι οι αγώνες της {league} και της προηγούμενης σεζόν, με το τελικό "
            "σκορ και την πρόβλεψη του μοντέλου.",
        ),
        page(
            page_path("standings"),
            f"Βαθμολογία Basket League {season}",
            f"Η βαθμολογία της {league}: νίκες, ήττες, διαφορά πόντων, έδρα, φόρμα "
            "και δείκτης Elo για κάθε ομάδα.",
        ),
        page(
            page_path("standings", "projections"),
            f"Πιθανότητες σεζόν {season}: τίτλος, πλέι-οφ, υποβιβασμός",
            f"Προσομοίωση των αγώνων που απομένουν στη {league}: πόσο πιθανό είναι "
            "κάθε ομάδα να πάρει τον τίτλο, να μπει στα πλέι-οφ ή να υποβιβαστεί.",
        ),
        page(
            page_path("teams"),
            f"Ομάδες Basket League {season}",
            f"Οι {len(teams) or 14} ομάδες της {league} με σειρά δύναμης (Elo): "
            "τι είναι το Elo, ρεκόρ, φόρμα, αποτελέσματα και πρόγραμμα.",
        ),
        page(
            page_path("schedule"),
            f"Πρόγραμμα αγώνων Basket League {season}",
            f"Το πρόγραμμα της {league} ανά ημέρα, μήνα και ομάδα, με τις "
            "προβλέψεις για την επόμενη αγωνιστική.",
        ),
        page(
            page_path("model"),
            "Μοντέλο πρόβλεψης: πόσο εύστοχο είναι",
            "Η απόδοση του μοντέλου σε αγώνες που δεν χρησιμοποιήθηκαν για την εκπαίδευσή του: "
            "ποσοστό σωστών προβλέψεων, log-loss, Brier και βαθμονόμηση.",
        ),
        page(
            page_path("model", "metrics"),
            "Οδηγός δεικτών",
            "Τι σημαίνει κάθε αριθμός του site, από το Elo ως το log-loss, σε απλά ελληνικά.",
        ),
        page(
            page_path("model", "how"),
            "Πώς δουλεύει το μοντέλο πρόβλεψης",
            "Elo, φόρμα και ρεκόρ: πώς βγαίνει το προβλεπόμενο σκορ και η "
            "πιθανότητα νίκης για κάθε αγώνα.",
        ),
        page(
            page_path("about"),
            f"Σχετικά με το {name}",
            f"Τι είναι το {name}, πώς δουλεύει και γιατί κάθε πρόβλεψη "
            "καταγράφεται πριν από τον αγώνα.",
        ),
        page(
            page_path("privacy"),
            "Πολιτική Απορρήτου",
            "Πώς διαχειριζόμαστε τα μηνύματα, τα στατιστικά και τις επιλογές απορρήτου σας στο TipOff.",
        ),
        page(
            page_path("terms"),
            "Όροι Χρήσης",
            "Χρήση προβλέψεων, δεδομένων και περιεχομένου του TipOff.",
        ),
        page(
            page_path("contact"),
            "Επικοινωνία",
            f"Στείλτε μας μήνυμα για προτάσεις, διορθώσεις ή συνεργασίες με το {name}.",
        ),
        page(
            page_path("help"),
            "Οδηγίες",
            f"Πώς χρησιμοποιείτε το {name}: σελίδες, καρτέλες, δείκτες και σύμβολα.",
        ),
    ]
    for team in teams:
        # No article before the name: ο ΠΑΟΚ, η ΑΕΚ, το Περιστέρι differ in gender.
        shown = cfg.team_name(team)
        pages += [
            replace(
                page(
                    page_path("team", team=team),
                    f"{shown}: αποτελέσματα, πρόγραμμα, προβλέψεις",
                    f"{shown} στη {league}: ρεκόρ, φόρμα, Elo και οι προβλέψεις του "
                    "μοντέλου για τους επόμενους αγώνες.",
                ),
                ld=team_ld(team, data),
            ),
            page(
                page_path("team", "results", team),
                f"{shown}: αποτελέσματα {season}",
                f"{shown}: όλα τα αποτελέσματα στη {league}, με την πρόβλεψη "
                "του μοντέλου για κάθε αγώνα.",
            ),
            page(
                page_path("team", "schedule", team),
                f"{shown}: πρόγραμμα αγώνων {season}",
                f"{shown}: οι επόμενοι αγώνες στη {league}.",
            ),
        ]
    pages += [match_page(m, league, data=data) for m in season_matches(data)]
    if lang == "en":
        return english_pages(data)
    return pages


def english_pages(data: dict) -> list[Page]:
    """Every English address and its search-facing metadata.

    The browser UI uses the same current data as Greek, while these complete
    English titles and descriptions make each ``/en`` URL independently useful
    to readers and search engines.
    """
    name, season = cfg.SITE_NAME, data.get("season", "")
    league = f"Greek Basketball League {season}".strip()
    teams = [r["team"] for r in data.get("standings", [])]

    def path(page: str, tab: str | None = None, team: str | None = None) -> str:
        return page_path(page, tab, team, lang="en")

    def page(address: str, title: str, description: str) -> Page:
        return Page(address, f"{title} · {name}", description)

    pages = [
        Page(
            "/en",
            f"{name} · Greek Basketball Predictor",
            f"Basketball score predictions, win probabilities, standings and statistics for the {league}.",
        ),
        page(
            path("predictions"),
            "Greek Basketball Predictions",
            f"Predicted scores and win probabilities for the next round of the {league}, recorded before tip-off.",
        ),
        page(
            path("predictions", "history"),
            "Prediction History",
            "Every model prediction alongside the final score, with filters for season, team, outcome and model version.",
        ),
        page(
            path("predictions", "hits"),
            "Strong Favourites That Won",
            "Games where the favourite had 80% or more, and won.",
        ),
        page(
            path("predictions", "all"),
            "All Games: Predictions and Results",
            f"Every game from the {league} and the previous season, with final scores and model predictions.",
        ),
        page(
            path("standings"),
            f"Greek Basketball Standings {season}",
            f"{league} standings: wins, losses, point difference, home and away record, form and Elo rating.",
        ),
        page(
            path("standings", "projections"),
            f"Season Projections {season}: Title, Playoff and Relegation Chances",
            f"The remaining {league} games simulated thousands of times: each team's chance of the title, a playoff spot or relegation.",
        ),
        page(
            path("teams"),
            f"Greek Basketball Teams {season}",
            f"All {len(teams) or 14} teams in the {league} ranked by Elo strength: what Elo is, records, form, results and fixtures.",
        ),
        page(
            path("schedule"),
            f"Greek Basketball Schedule {season}",
            f"The {league} schedule by day, month and team, including predictions for the next round.",
        ),
        page(
            path("model"),
            "Prediction Model: How Accurate It Is",
            "Model performance evaluated on games it had not been trained on: prediction accuracy, log loss, Brier score and calibration.",
        ),
        page(
            path("model", "metrics"),
            "Metrics Guide",
            "A plain-English guide to every number on the site, from Elo to log loss.",
        ),
        page(
            path("model", "how"),
            "How the Prediction Model Works",
            "How Elo, recent form and record produce a predicted score and win probability for every game.",
        ),
        page(
            path("about"),
            f"About {name}",
            f"What {name} is, how it works, and why each prediction is recorded before tip-off.",
        ),
        page(
            path("privacy"),
            "Privacy Policy",
            "How TipOff handles your messages, site analytics and privacy choices.",
        ),
        page(path("terms"), "Terms of Use", "Using TipOff predictions, data and content."),
        page(
            path("contact"),
            "Contact",
            f"Contact {name} with suggestions, corrections or partnership enquiries.",
        ),
        page(path("help"), "Help", f"How to use {name}: pages, tabs, metrics and symbols."),
    ]
    for team in teams:
        shown = cfg.TEAM_NAMES_EN.get(team, team)
        pages += [
            replace(
                page(
                    path("team", team=team),
                    f"{shown}: Results, Schedule and Predictions",
                    f"{shown} in the {league}: record, form, Elo rating and model predictions for upcoming games.",
                ),
                ld=team_ld(team, data, "en"),
            ),
            page(
                path("team", "results", team),
                f"{shown}: Results {season}",
                f"All {shown} results in the {league}, with a model prediction for each game.",
            ),
            page(
                path("team", "schedule", team),
                f"{shown}: Schedule {season}",
                f"Upcoming {shown} fixtures in the {league}.",
            ),
        ]
    pages += [match_page(m, league, "en", data) for m in season_matches(data)]
    return pages


def route_table(pages: list[Page], lang: str = "el") -> dict:
    """What the JS router needs: the slugs, and each address's title + description."""
    return {
        "pages": PAGE_SLUGS,
        "tabs": TAB_SLUGS,
        "nav": [list(item) for item in (EN_NAV_PAGES if lang == "en" else NAV_PAGES)],
        "meta": {p.path: [p.title, p.description] for p in pages},
        "prefix": "en" if lang == "en" else "",
    }


def other_language_path(path: str, lang: str) -> str:
    """The same address in the other language: "/standings" <-> "/en/standings", "/" <-> "/en"."""
    if lang == "en":
        return path.removeprefix("/en") or "/"
    return "/en" if path == "/" else "/en" + path


def page_key(path: str) -> str:
    """Which menu entry an address belongs to: "/teams/paok" -> "teams"."""
    parts = path.strip("/").split("/")
    first = (
        parts[1]
        if parts and parts[0] == "en" and len(parts) > 1
        else ("" if parts == ["en"] else parts[0])
    )
    return next((k for k, v in PAGE_SLUGS.items() if v == first), "home")


def static_nav(path: str, lang: str = "el") -> str:
    """The main menu as plain links, so crawlers that don't run JS still find every page."""
    active = page_key(path)
    nav_pages = EN_NAV_PAGES if lang == "en" else NAV_PAGES
    return "".join(
        f'<a href="{page_path(k, lang=lang)}" data-k="{k}"'
        + (' class="active" aria-current="page"' if k == active else "")
        + f">{html.escape(label)}</a>"
        for k, label in nav_pages
    )


def analytics_tag(mode: str | None) -> str:
    """Cloudflare Web Analytics beacon: cookieless, live site only (so test and
    desktop visits never count). It also follows our in-page navigation."""
    if mode != "live" or not cfg.CLOUDFLARE_ANALYTICS_TOKEN:
        return ""
    beacon = html.escape(json.dumps({"token": cfg.CLOUDFLARE_ANALYTICS_TOKEN}), quote=True)
    tag = (
        f'<meta name="tipoff-analytics" content="{beacon}" data-url="{cfg.CLOUDFLARE_BEACON_URL}">'
    )
    return "\n" + tag


def structured_data(page: Page, labels: dict[str, str], lang: str = "el") -> str:
    """schema.org JSON-LD: the site's name for Google's results (home) and the
    breadcrumb trail (every other page). Data only: browsers never execute it,
    so the CSP doesn't need to allow it."""
    url = cfg.SITE_URL
    if page.path in ("/", "/en"):  # each language's home names the site
        home = f"{url}/" if page.path == "/" else f"{url}/en"
        data = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebSite",
                    "@id": f"{home}#website",
                    "name": cfg.SITE_NAME,
                    "alternateName": f"{cfg.SITE_NAME} · {cfg.SITE_TAGLINE}",
                    "url": home,
                    "inLanguage": lang,
                    "description": page.description,
                    "publisher": {"@id": f"{url}/#organization"},
                },
                {
                    "@type": "Organization",
                    "@id": f"{url}/#organization",
                    "name": cfg.SITE_NAME,
                    "url": f"{url}/",
                    "logo": f"{url}/apple-touch-icon.png",
                },
            ],
        }
    else:
        data = {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": i,
                    "name": name,
                    "item": url + ("/" if path == "/" else path),
                }
                for i, (path, name) in enumerate(breadcrumbs(page.path, labels, lang), start=1)
            ],
        }
    if page.ld:
        data = {"@context": data.pop("@context"), "@graph": [data, page.ld]}
    return f'<script type="application/ld+json">{json_payload(data)}</script>'


def share_meta(page: Page, mode: str | None, lang: str = "el") -> str:
    """Open Graph / Twitter card tags (link previews in Viber, Messenger, Facebook,
    X, Slack...) and the canonical address (search engines index tipoff.gr, not
    the *.web.app aliases). Search Console is verified by a DNS TXT record.

    Previews need an absolute image URL, so the card always points at SITE_URL.
    """
    name, url = cfg.SITE_NAME, cfg.SITE_URL
    title = html.escape(page.title, quote=True)
    desc = html.escape(page.description, quote=True)
    address = url + ("/" if page.path == "/" else page.path)
    image = f"{url}/{page.image or cfg.SHARE_CARD_FILE}"
    image_alt = page.title if page.image else name
    locale = "en_US" if lang == "en" else "el_GR"
    tags = [
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{html.escape(name, quote=True)}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        f'<meta property="og:url" content="{address}">',
        f'<meta property="og:image" content="{image}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{html.escape(image_alt, quote=True)}">',
        f'<meta property="og:locale" content="{locale}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{desc}">',
        f'<meta name="twitter:image" content="{image}">',
    ]
    if mode == "live":
        tags.append(f'<link rel="canonical" href="{address}">')
        # Each page and its translation point at each other (hreflang); Greek is the default.
        greek = page.path if lang == "el" else other_language_path(page.path, lang)
        english = other_language_path(greek, "el")
        for code, path in (("el", greek), ("en", english), ("x-default", greek)):
            href = url + ("/" if path == "/" else path)
            tags.append(f'<link rel="alternate" hreflang="{code}" href="{href}">')
    return "\n".join(tags)


# --- Page content as plain HTML ---------------------------------------------------------
# The JS draws every page, so without it a page was one heading and one sentence. These
# write the same facts (tables, predictions, results) into the HTML, with links: search
# engines read them on their first visit, and every match page is linked from its teams,
# the schedule and the game lists. Inside the invisible .ssr block that the JS replaces.


def _day(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def _link(href: str, text: str) -> str:
    return f'<a href="{html.escape(href, quote=True)}">{html.escape(text)}</a>'


def _list(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else ""


def _table(head: list[str], rows: list[list]) -> str:
    """Cells are HTML already (escape text before)."""
    if not rows:
        return ""
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def _section(title: str, inner: str) -> str:
    return f"<section><h2>{html.escape(title)}</h2>{inner}</section>" if inner else ""


class _Content:
    """The plain-HTML content of one language's pages (lookups built once per page)."""

    def __init__(self, data: dict, lang: str):
        self.data, self.lang = data, lang
        self.season = data.get("season")
        self.matches = {match_slug(m["d"], m["home"], m["away"]): m for m in season_matches(data)}
        # Every standings field filled, so partial data (tests, a new season) still renders.
        blank = {"gp": 0, "w": 0, "l": 0, "pf": 0, "pa": 0, "diff": 0, "elo": "–", "form": []}
        self.rows = {
            r["team"]: {**blank, "pos": i, **r}
            for i, r in enumerate(data.get("standings", []), start=1)
        }
        self.teams = {slug(team): team for team in self.rows}

    def t(self, el: str, en: str) -> str:
        return en if self.lang == "en" else el

    def name(self, team: str) -> str:
        return cfg.team_name(team, self.lang)

    def team(self, team: str, tab: str | None = None) -> str:
        return _link(page_path("team", tab, team, self.lang), self.name(team))

    def game(self, d: str, home: str, away: str, middle: str = "–") -> str:
        """ "ΠΑΟΚ 96–83 ΑΕΚ", a link to the match page when the game has one."""
        text = f"{self.name(home)} {middle} {self.name(away)}"
        if match_slug(d, home, away) in self.matches:
            return _link(match_path(d, home, away, self.lang), text)
        return html.escape(text)

    def resolve(self, path: str) -> tuple[str, str | None, object]:
        """Address -> (page, tab, subject): ("team", "results", "PAOK"), ("match", None, m)."""
        parts = [p for p in path.strip("/").split("/") if p]
        if parts[:1] == ["en"]:
            parts = parts[1:]
        if not parts:
            return "home", None, None
        page = next((k for k, v in PAGE_SLUGS.items() if v and v == parts[0]), "")
        rest = parts[1:]
        if page == "matches":
            return "match", None, self.matches.get(rest[0] if rest else "")
        if page == "teams" and rest:
            tab = next((k for k, v in TAB_SLUGS["team"].items() if v == "/".join(rest[1:])), None)
            return "team", tab, self.teams.get(rest[0])
        tab = next((k for k, v in TAB_SLUGS.get(page, {}).items() if v == "/".join(rest)), None)
        return page, tab, None

    # -- sections ---------------------------------------------------------------------
    def next_round(self) -> str:
        items = []
        for p in self.data.get("next", []):
            when = _day(p["d"]) + (f" {p['t']}" if p.get("t") else "")
            fav, pct = self.name(p["w"]), _fav_pct(p["p"])
            pick = self.t(
                f"πρόβλεψη {p['phs']}–{p['pas']}, φαβορί {fav} με {pct}%",
                f"prediction {p['phs']}–{p['pas']}, {fav} favourite at {pct}%",
            )
            items.append(f"{when}: {self.game(p['d'], p['home'], p['away'])}: {html.escape(pick)}")
        return _section(
            self.t("Προβλέψεις επόμενης αγωνιστικής", "Next round predictions"), _list(items)
        )

    def standings(self) -> str:
        rows = [
            [
                r["pos"],
                self.team(r["team"]),
                r["gp"],
                r["w"],
                r["l"],
                f"{r['pf']}–{r['pa']}",
                f"{r['diff']:+d}",
                r["elo"],
            ]
            for r in self.rows.values()
        ]
        head = self.t("# Ομάδα Αγ Ν Η Πόντοι Διαφορά Elo", "# Team GP W L Points Diff Elo").split()
        return _section(
            self.t(f"Βαθμολογία {self.season}", f"Standings {self.season}"), _table(head, rows)
        )

    def projections(self) -> str:
        proj = self.data.get("projection") or {}
        rows = [
            [
                self.team(r["team"]),
                f"{r['title'] * 100:.1f}%",
                f"{r['playoffs'] * 100:.1f}%",
                f"{r['relegation'] * 100:.1f}%",
                f"{r['exp_w']:.1f}–{r['exp_l']:.1f}",
            ]
            for r in proj.get("teams", [])
        ]
        head = (
            ["Team", "Title", "Playoffs", "Relegation", "Expected W–L"]
            if self.lang == "en"
            else ["Ομάδα", "Τίτλος", "Πλέι-οφ", "Υποβιβασμός", "Αναμενόμενο ρεκόρ"]
        )
        runs = proj.get("runs", 0)
        title = self.t(f"Πιθανότητες από {runs} προσομοιώσεις", f"Chances from {runs} simulations")
        return _section(title, _table(head, rows))

    def elo_ranking(self) -> str:
        ranked = sorted(self.rows.values(), key=lambda r: -r["elo"] if r["elo"] != "–" else 0)
        items = [
            f"#{i} {self.team(r['team'])}: Elo {r['elo']}, {r['w']}-{r['l']}, "
            + html.escape(
                self.t(f"θέση {r['pos']} στη βαθμολογία", f"position {r['pos']} in the table")
            )
            for i, r in enumerate(ranked, start=1)
        ]
        return _section(
            self.t("Οι ομάδες με σειρά δύναμης (Elo)", "Teams by strength (Elo)"), _list(items)
        )

    def pick_text(self, pick: dict | None, winner: str | None = None, label: bool = True) -> str:
        if not pick:
            return ""
        text = f"{pick['phs']}–{pick['pas']}"
        if label:
            text = self.t("πρόβλεψη ", "prediction ") + text
        if winner:
            right = pick["w"] == winner
            text += self.t(
                " (σωστός νικητής)" if right else " (λάθος νικητής)",
                " (right winner)" if right else " (wrong winner)",
            )
        return text

    def results(self, games: list[dict], title: str) -> str:
        items = []
        for g in sorted(games, key=lambda g: g["d"], reverse=True):
            winner = g["home"] if g["hs"] > g["as"] else g["away"]
            pick = self.pick_text(g.get("pick"), winner)
            score = self.game(g["d"], g["home"], g["away"], f"{g['hs']}–{g['as']}")
            items.append(f"{_day(g['d'])}: {score}" + (f", {html.escape(pick)}" if pick else ""))
        return _section(title, _list(items))

    def season_games(self, team: str | None = None) -> list[dict]:
        return [
            g
            for g in self.data.get("games", [])
            if g.get("s") == self.season and team in (None, g["home"], g["away"])
        ]

    def schedule(self, team: str | None = None, limit: int | None = None) -> str:
        games = [u for u in self.data.get("upcoming", []) if team in (None, u["home"], u["away"])]
        items = [
            _day(u["d"])
            + (f" {u['t']}" if u.get("t") else "")
            + ": "
            + self.game(u["d"], u["home"], u["away"])
            for u in games[:limit]
        ]
        return _section(self.t("Επόμενοι αγώνες", "Upcoming games"), _list(items))

    def log(self, rows: list[dict], title: str) -> str:
        items = []
        for r in sorted(rows, key=lambda r: r["d"], reverse=True):
            line = f"{_day(r['d'])}: {self.game(r['d'], r['home'], r['away'])}: "
            text = self.t(f"πρόβλεψη {r['phs']}–{r['pas']}", f"prediction {r['phs']}–{r['pas']}")
            if r.get("ahs") is not None:
                text += self.t(", αποτέλεσμα ", ", result ") + f"{r['ahs']}–{r['aas']}"
                text += self.t(" ✓" if r.get("ok") else " ✗", " ✓" if r.get("ok") else " ✗")
            if r.get("retro"):
                text += self.t(" (αναδρομική)", " (retroactive)")
            items.append(line + html.escape(text))
        return _section(title, _list(items))

    def team_summary(self, team: str) -> str:
        r = self.rows.get(team)
        if not r:
            return ""
        form = " ".join(self.t({"W": "Ν", "L": "Η"}.get(f, f), f) for f in r.get("form", []))
        w, lost = r["w"], r["l"]
        text = self.t(
            f"{self.name(team)}: {w} {'νίκη' if w == 1 else 'νίκες'}, "
            f"{lost} {'ήττα' if lost == 1 else 'ήττες'}, θέση {r['pos']} στη βαθμολογία, "
            f"πόντοι {r['pf']}–{r['pa']} ({r['diff']:+d}), Elo {r['elo']}, φόρμα {form}.",
            f"{self.name(team)}: {w} {'win' if w == 1 else 'wins'}, "
            f"{lost} {'loss' if lost == 1 else 'losses'}, position {r['pos']} in the table, "
            f"points {r['pf']}–{r['pa']} ({r['diff']:+d}), Elo {r['elo']}, form {form}.",
        )
        venue = cfg.TEAM_VENUES.get(team, {}).get(self.lang)
        if venue:
            text += self.t(" Έδρα: ", " Home arena: ") + ", ".join(venue) + "."
        return f"<p>{html.escape(text)}</p>"

    def match(self, m: dict) -> str:
        home, away = m["home"], m["away"]
        parts = []
        pick = m.get("pick")
        venue = cfg.TEAM_VENUES.get(home, {}).get(self.lang)
        if venue:
            place = self.t("Γήπεδο: ", "Venue: ") + ", ".join(venue) + "."
            parts.append(f"<p>{html.escape(place)}</p>")
        if m["played"]:
            winner = home if m["hs"] > m["as"] else away
            line = (
                self.t("Αποτέλεσμα: ", "Result: ")
                + f"{self.name(home)} {m['hs']}–{m['as']} {self.name(away)}"
            )
            if pick:
                line += (
                    ". "
                    + self.t("Πρόβλεψη TipOff: ", "TipOff prediction: ")
                    + self.pick_text(pick, winner, label=False)
                )
            parts.append(f"<p>{html.escape(line)}.</p>")
        elif pick:
            fav, pct = self.name(pick["w"]), _fav_pct(pick["p"])
            line = self.t(
                f"Πρόβλεψη TipOff: {self.name(home)} {pick['phs']}–{pick['pas']} {self.name(away)},"
                f" φαβορί {fav} με {pct}%.",
                f"TipOff prediction: {self.name(home)} {pick['phs']}–{pick['pas']} {self.name(away)},"
                f" {fav} favourite at {pct}%.",
            )
            parts.append(f"<p>{html.escape(line)}</p>")
        today = "".join(self.team_summary(t) for t in (home, away))
        parts.append(_section(self.t("Οι δύο ομάδες σήμερα", "Both teams today"), today))
        links = _list([self.team(home), self.team(away)])
        meetings = [g for g in self.data.get("games", []) if {g["home"], g["away"]} == {home, away}]
        parts.append(self.results(meetings, self.t("Όλες οι αναμετρήσεις τους", "Every meeting")))
        parts.append(_section(self.t("Ομάδες", "Teams"), links))
        return "".join(parts)

    def model(self) -> str:
        m = self.data.get("model") or {}
        if not m.get("n_test"):
            return ""
        text = self.t(
            f"Σε {m['n_test']} αγώνες που δεν είχε δει το μοντέλο: σωστός νικητής στο "
            f"{m['acc'] * 100:.0f}%, log-loss {m['ll']}, Brier {m['brier']}, μέσο λάθος στη "
            f"διαφορά πόντων {m['margin_mae']} και στο σύνολο πόντων {m['total_mae']}. "
            f"Μόνο με το Elo: {m['elo_acc'] * 100:.0f}% και log-loss {m['elo_ll']}.",
            f"On {m['n_test']} games the model had not seen: right winner in "
            f"{m['acc'] * 100:.0f}%, log loss {m['ll']}, Brier {m['brier']}, average error of "
            f"{m['margin_mae']} points on the margin and {m['total_mae']} on the total. "
            f"Elo alone: {m['elo_acc'] * 100:.0f}% and log loss {m['elo_ll']}.",
        )
        return f"<p>{html.escape(text)}</p>"

    # -- pages ------------------------------------------------------------------------
    def render(self, path: str) -> str:
        page, tab, subject = self.resolve(path)
        log = self.data.get("log", [])
        if page == "home":
            return self.next_round() + self.standings()
        if page == "predictions" and tab == "next":
            return self.next_round()
        if page == "predictions" and tab == "history":
            return self.log(log, self.t("Όλες οι προβλέψεις", "Every prediction"))
        if page == "predictions" and tab == "hits":
            hits = [
                r
                for r in log
                if r.get("ok") and not r.get("retro") and max(r["p"], 1 - r["p"]) >= 0.8
            ]
            return self.log(
                hits,
                self.t("Φαβορί 80% και πάνω που κέρδισαν", "Favourites at 80% or more that won"),
            )
        if page == "predictions" and tab == "all":
            return self.results(
                self.season_games(), self.t(f"Αγώνες {self.season}", f"Games {self.season}")
            )
        if page == "standings":
            return self.projections() if tab == "projections" else self.standings()
        if page == "teams" and subject is None:
            return self.elo_ranking()
        if page == "schedule":
            return self.next_round() + self.schedule()
        if page == "model" and tab == "performance":
            return self.model()
        if page == "team" and subject:
            played = self.results(
                self.season_games(subject),
                self.t(f"Αποτελέσματα {self.season}", f"Results {self.season}"),
            )
            if tab == "results":
                return played
            if tab == "schedule":
                return self.schedule(subject)
            return self.team_summary(subject) + self.schedule(subject, 5) + played
        if page == "match" and subject:
            return self.match(subject)
        return ""

    def lastmod(self, path: str) -> str | None:
        """When the page's content last changed (sitemap <lastmod>); None for fixed pages."""
        page, tab, subject = self.resolve(path)
        last_game = self.data.get("last_game")
        logged = max((r.get("at", "")[:10] for r in self.data.get("log", [])), default="")
        newest = max(filter(None, [last_game, logged]), default=None)
        if page == "match" and subject:
            return subject["d"] if subject["played"] else newest
        if page == "team" and subject and tab == "results":
            return max((g["d"] for g in self.season_games(subject)), default=None)
        if page in ("home", "predictions", "schedule", "team"):
            return newest
        if page in ("standings", "teams") or (page == "model" and tab == "performance"):
            return last_game
        return None


def page_content(data: dict, path: str, lang: str = "el") -> str:
    """The page's facts as plain HTML (see _Content); empty for text-only pages."""
    return _Content(data, lang).render(path)


def page_lastmods(data: dict, paths: list[str], lang: str = "el") -> dict[str, str]:
    """Address -> yyyy-mm-dd of its last change, for the sitemap (fixed pages left out)."""
    content = _Content(data, lang)
    return {p: d for p in paths if (d := content.lastmod(p))}


def render_page(
    data: dict,
    page: Page,
    noindex: bool = False,
    labels: dict[str, str] | None = None,
    lang: str = "el",
) -> str:
    """One page: its own <head> (title, description, canonical, JSON-LD), the shared
    shell with the menu as plain links, and the shared files. The JS then renders
    the content for the address.

    ``<main>`` starts with the page's heading and description, so crawlers that
    don't run JS still read what the page is about. It is invisible (no flash
    before the JS replaces it) but in the HTML.
    """
    mode = data.get("site", {}).get("mode")
    # Preview links are for checking a change, not for search engines.
    noindex = noindex or mode == "preview"
    # Refresh only works through the desktop app; elsewhere it must not flash before app.js runs.
    refresh_hidden = "" if mode in (None, "local") else " hidden"
    robots = '\n<meta name="robots" content="noindex, nofollow">' if noindex else ""
    name, tagline = cfg.SITE_NAME, cfg.SITE_TAGLINE
    if labels is None:
        labels = address_labels([r["team"] for r in data.get("standings", [])], lang)
    found = page.path not in (NOT_FOUND_PATH, EN_NOT_FOUND_PATH)
    heading = html.escape(page.title.removesuffix(f" · {name}"))
    body = page_content(data, page.path, lang) if found else ""
    intro = f'<div class="ssr"><h1>{heading}</h1><p>{html.escape(page.description)}</p>{body}</div>'
    language_url = other_language_path(page.path, lang)
    other = "el" if lang == "en" else "en"

    def t(el: str, en: str) -> str:
        """Shell text in the page's language (the JS has the same T())."""
        return en if lang == "en" else el

    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<meta http-equiv="Content-Security-Policy" content="{content_security_policy(mode)}">{robots}
<meta name="description" content="{html.escape(page.description, quote=True)}">
<title>{html.escape(page.title)}</title>
{icon_links()}
{share_meta(page, mode, lang) if found else ""}
{structured_data(page, labels, lang) if found else ""}
<meta name="theme-color" content="#0b1647">
<link rel="preload" href="/fonts/inter.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/app.css">
<script src="/{"data-en.js" if lang == "en" else "data.js"}" defer></script>
<script src="/app.js" defer></script>{analytics_tag(mode)}
</head>
<body>
<div class="viz-root">
  <a class="skip-link" href="#app">{t("Μετάβαση στο περιεχόμενο", "Skip to content")}</a>
  <header class="site-head">
    <a class="brand" href="{page_path("home", lang=lang)}" aria-label="{name}, {t("αρχική", "home")}"><span class="brand-badge" aria-hidden="true"><img src="/favicon.svg" alt=""></span><span class="brand-text"><b>{name}</b><small>{tagline}</small></span></a>
    <nav id="nav" aria-label="{t("Κύρια πλοήγηση", "Main navigation")}">{static_nav(page.path, lang)}</nav>
    <div class="head-tools">
      <a class="lang-switch" href="{language_url}" hreflang="{other}" lang="{other}" aria-label="{t("EN: English", "ΕΛ: Ελληνικά")}" title="{t("English", "Ελληνικά")}"><img class="flag" src="/flag-{t("gb", "gr")}.svg" alt="" width="21" height="14">{t("EN", "ΕΛ")}</a>
      <button id="refresh" class="btn btn-primary" type="button"{refresh_hidden} title="{t("Φέρνει τα πιο πρόσφατα αποτελέσματα και ενημερώνει τις προβλέψεις", "Gets the latest results and updates the predictions")}"><span class="spin" aria-hidden="true">⟳</span> {t("Ανανέωση", "Refresh")}</button>
      <label class="focus-pick"><span>{t("Η ομάδα σας", "Your team")}</span><select id="focus" aria-label="{t("Η ομάδα σας", "Your team")}"></select></label>
      <a class="icon-btn" href="{page_path("help", lang=lang)}" aria-label="{t("Οδηγίες", "Help")}" title="{t("Οδηγίες", "Help")}">?</a>
      <button id="theme" class="icon-btn" type="button" aria-label="{t("Αλλαγή θέματος", "Change theme")}" title="{t("Σκοτεινό / φωτεινό", "Dark / light")}">◐</button>
    </div>
    <div class="scroll-progress" id="scroll-progress" aria-hidden="true"></div>
  </header>
  <main id="app" tabindex="-1">{intro if found else ""}</main>
  <footer class="site-foot" id="foot"></footer>
  <!-- Overlays stay inside .viz-root: the theme tokens (colours, fonts) live there. -->
  <button class="to-top" id="to-top" type="button" aria-label="{t("Πάνω", "Back to top")}">↑</button>
  <div id="tip" class="tip" role="tooltip" hidden></div>
  <div id="toast" class="toast" role="status" aria-live="polite" hidden></div>
</div>
</body>
</html>"""


def render_html(data: dict) -> str:
    """The home page (index.html)."""
    return render_page(data, site_pages(data)[0])


def manifest_json() -> str:
    """Web app manifest: lets phones install the site as an app (icon on the home
    screen, full-screen window). Icons are rasterised from favicon.svg."""
    return json.dumps(
        {
            "name": f"{cfg.SITE_NAME} · {cfg.SITE_TAGLINE}",
            "short_name": cfg.SITE_NAME,
            "description": cfg.SITE_SLOGAN,
            "lang": "el",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "background_color": "#0b1647",
            "theme_color": "#0b1647",
            "icons": [
                {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                {"src": "/favicon.svg", "sizes": "any", "type": "image/svg+xml"},
            ],
        },
        ensure_ascii=False,
        indent=1,
    )


SERVICE_WORKER = """// TipOff service worker: makes the site installable and readable offline.
// Network first, so fresh data always wins; the cached copy serves when offline.
// Only this site's GET requests are handled (never the local /api/, never Firestore).
const CACHE = 'tipoff-__VERSION__';
const SHELL = ['/', '/en', '/app.css', '/app.js', '/data.js', '/data-en.js', '/favicon.svg', '/manifest.json'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return;
  e.respondWith(fetch(req).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  }).catch(() => caches.match(req).then(hit => {
    // Offline on an uncached address: the home shell renders any address (the router reads the URL).
    if (hit || req.mode !== 'navigate') return hit;
    return caches.match(url.pathname === '/en' || url.pathname.startsWith('/en/') ? '/en' : '/');
  })));
});
"""


def service_worker(files: dict[str, str]) -> str:
    """sw.js with a cache name that changes whenever the code or the data changes,
    so visitors never keep an old copy longer than one visit."""
    digest = hashlib.sha1(
        "".join(files[n] for n in ("app.css", "app.js", "data.js", "data-en.js")).encode("utf-8")
    ).hexdigest()[:10]
    return SERVICE_WORKER.replace("__VERSION__", digest)


def render_site(data: dict) -> dict[str, str]:
    """Every generated file of the site: name in dashboard/ -> content."""
    pages = site_pages(data)
    en_pages = site_pages(data, lang="en")
    labels = address_labels([r["team"] for r in data.get("standings", [])])
    labels |= match_labels(data)
    en_labels = address_labels([r["team"] for r in data.get("standings", [])], lang="en")
    en_labels |= match_labels(data, "en")
    payload = json_payload(
        {
            **data,
            "lang": "el",
            "team_names": cfg.TEAM_NAMES_EL,
            "venues": venue_names("el"),
            "routes": route_table(pages),
        }
    )
    en_brand = {**data.get("brand", {}), "slogan": cfg.SITE_SLOGAN_EN}
    en_payload = json_payload(
        {
            **data,
            "lang": "en",
            "brand": en_brand,
            "team_names": cfg.TEAM_NAMES_EN,
            "venues": venue_names("en"),
            "routes": route_table(en_pages, lang="en"),
        }
    )
    not_found = Page(NOT_FOUND_PATH, f"Η σελίδα δεν βρέθηκε · {cfg.SITE_NAME}", "")
    files = {
        "app.css": bundle_css(),
        "app.js": bundle_js(),
        "data.js": f"window.TIPOFF_DATA = {payload};\n",
        "data-en.js": f"window.TIPOFF_DATA = {en_payload};\n",
        NOT_FOUND_FILE: render_page(data, not_found, noindex=True, labels=labels),
        EN_NOT_FOUND_FILE: render_page(
            data,
            Page(EN_NOT_FOUND_PATH, f"Page not found · {cfg.SITE_NAME}", ""),
            noindex=True,
            labels=en_labels,
            lang="en",
        ),
    }
    files.update({page_file(p.path): render_page(data, p, labels=labels) for p in pages})
    files.update(
        {page_file(p.path): render_page(data, p, labels=en_labels, lang="en") for p in en_pages}
    )
    files["manifest.json"] = manifest_json()
    files["sw.js"] = service_worker(files)
    return files

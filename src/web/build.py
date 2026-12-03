"""The one-call site update used by the Refresh button, scripts/build_dashboard.py
and the scheduled GitHub Actions run (.github/workflows/site.yml)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from src import config as cfg
from src.model import PredictorBundle, train_and_save
from src.predict import load_fixtures_from_csv
from src.prediction_log import append_predictions, load_log
from src.sync import safe_sync
from src.web.cards import write_match_cards
from src.web.data import build_dashboard
from src.web.render import ASSETS_DIR, ICON_FILES, page_lastmods, render_site, site_pages


def update_site(sync: bool = True, log: bool = True, pull: bool = False) -> str:
    """[git pull | sync] -> [retrain] -> predict -> [log] -> write dashboard/index.html.

    ``pull`` fetches the data the cloud run committed (cfg.CLOUD_SYNC mode);
    ``sync`` calls the API directly. Either one retrains. Never raises on API or
    git trouble; returns a short human-readable status for the console / toast.
    """
    lines = []
    if pull:
        before = _head()
        lines.append(pull_latest())
        if _code_changed(before):
            # The pull brought new Python code, but this process still runs the old
            # modules: build in a fresh process instead of mixing old and new until
            # the app restarts (bug hunt #35).
            lines.append(_build_in_subprocess(log))
            return "\n".join(lines)
    if sync:
        lines.append(safe_sync())
    if (sync or pull) and not failed(lines):
        # Only a successful pull/sync counts: after a failure the next launch retries
        # instead of showing stale data for hours (bug hunt #23).
        cfg.LAST_SYNC_FILE.parent.mkdir(parents=True, exist_ok=True)
        cfg.LAST_SYNC_FILE.write_text(pd.Timestamp.now().isoformat(), encoding="utf-8")
    if sync or pull or not cfg.MODEL_FILE.exists():
        bundle = train_and_save()
    else:
        bundle = PredictorBundle.load()
    data, preds = build_dashboard(bundle)
    if log:
        # Only games not played yet may be re-logged with fresh numbers. A game dated
        # before today keeps its pre-game row: after a failed sync it is still listed
        # as upcoming, and overwriting it would turn a real pre-game prediction into a
        # retroactive one for good (bug hunt #15).
        now = pd.Timestamp.now(tz=cfg.SITE_TIMEZONE).tz_localize(None)
        is_past = [has_started(p.date, p.time, now) for p in preds]
        append_predictions([p for p, past in zip(preds, is_past, strict=True) if not past])
        append_predictions(
            [p for p, past in zip(preds, is_past, strict=True) if past], overwrite=False
        )
        # The site shows the log (Ιστορικό): rebuild so it includes what was just logged,
        # or the history would trail the next-round card by a day.
        data, preds = build_dashboard(bundle)
    out_dir = cfg.DASHBOARD_FILE.parent
    pages = write_pages(out_dir, render_site(data))
    el = [p.path for p in site_pages(data)]
    en = [p.path for p in site_pages(data, lang="en")]
    lastmod = page_lastmods(data, el) | page_lastmods(data, en, "en")
    write_site_files(out_dir, paths=el + en, lastmod=lastmod)
    write_match_cards(out_dir, data)
    lines.append(f"Site written: {pages} pages ({len(preds)} next-round prediction(s)).")
    return "\n".join(lines)


def has_started(date: str, time: str, now: pd.Timestamp) -> bool:
    """Whether a game (dd/mm/yyyy, "HH:MM" Athens or blank) has begun by ``now``.

    Without a tip-off time the whole game day counts as not started: a game-day
    change logged in the morning still reaches the log (bug hunt #34).
    """
    day = pd.to_datetime(date, dayfirst=True)
    if not time:
        return day < now.normalize()
    hours, minutes = (int(x) for x in time.split(":")[:2])
    return day + pd.Timedelta(hours=hours, minutes=minutes) <= now


_code_marker: dict[str, bool] = {"stale": False}


def _head() -> str:
    try:
        result = _git("rev-parse", "HEAD")
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def _code_changed(before: str) -> bool:
    """Whether src/ changed between ``before`` and HEAD (or in an earlier pull)."""
    after = _head()
    if before and after and before != after:
        try:
            diff = _git("diff", "--name-only", before, after, "--", "src")
        except (OSError, subprocess.TimeoutExpired):
            diff = None
        if diff is not None and diff.stdout.strip():
            _code_marker["stale"] = True
    return _code_marker["stale"]


def _build_in_subprocess(log: bool) -> str:
    args = [sys.executable, str(cfg.PROJECT_ROOT / "scripts" / "build_dashboard.py"), "--no-sync"]
    if not log:
        args.append("--no-log")
    try:
        result = subprocess.run(
            args, cwd=cfg.PROJECT_ROOT, capture_output=True, text=True, timeout=600
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Build: skipped — {exc}"
    lines = (result.stdout or result.stderr).strip().splitlines()
    status = next((x for x in reversed(lines) if x.startswith("Site written")), None)
    if result.returncode != 0 or status is None:
        return "Build: skipped — " + (lines[-1] if lines else "error")
    return status + " (new code: restart the app when convenient)"


def failed(lines: Iterable[str]) -> bool:
    """Whether a status from update_site reports a failed pull or sync.

    Only "Sync: skipped" / "Pull: skipped" mean failure: a successful sync can still
    mention "tied game(s) skipped (retry next sync)" (bug hunt #25).
    """
    return any(
        line.startswith(("Sync: skipped", "Pull: skipped", "Build: skipped"))
        for text in lines
        for line in text.splitlines()
    )


def write_pages(out_dir: Path, files: dict[str, str]) -> int:
    """Write render_site()'s files and drop pages left over from an earlier build
    (e.g. a relegated team). Returns the number of HTML pages."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        path = out_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    keep = {(out_dir / name).resolve() for name in files}
    for old in out_dir.rglob("*.html"):
        if old.resolve() not in keep:
            old.unlink()
    return sum(name.endswith(".html") for name in files)


def write_site_files(
    out_dir: Path,
    mode: str | None = None,
    paths: Iterable[str] = ("/",),
    lastmod: dict[str, str] | None = None,
) -> None:
    """Files the hosting serves next to the pages: crests, icons, share card, robots, sitemap.

    The live site invites search engines (robots.txt + sitemap.xml listing every
    address under SITE_URL, with the day each page last changed when ``lastmod``
    knows it; fixed pages get none rather than a date that isn't true); preview
    builds forbid crawling, on top of their noindex header.
    """
    mode = mode or cfg.SITE_MODE
    shutil.copytree(cfg.CRESTS_DIR, out_dir / cfg.CRESTS_DIR.name, dirs_exist_ok=True)
    shutil.copyfile(ASSETS_DIR / cfg.SHARE_CARD_FILE, out_dir / cfg.SHARE_CARD_FILE)
    (out_dir / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS_DIR / "fonts" / "inter.woff2", out_dir / "fonts" / "inter.woff2")
    for name, source in ICON_FILES.items():
        shutil.copyfile(ASSETS_DIR / source, out_dir / name)
    if mode == "live":
        robots = f"User-agent: *\nAllow: /\nSitemap: {cfg.SITE_URL}/sitemap.xml\n"
    else:
        robots = "User-agent: *\nDisallow: /\n"
    (out_dir / "robots.txt").write_text(robots, encoding="utf-8")
    lastmod = lastmod or {}
    urls = "".join(
        f"  <url><loc>{cfg.SITE_URL}{'/' if path == '/' else path}</loc>"
        + (f"<lastmod>{lastmod[path]}</lastmod>" if path in lastmod else "")
        + "</url>\n"
        for path in paths
    )
    (out_dir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n",
        encoding="utf-8",
    )


def local_refresh_kwargs() -> dict[str, bool]:
    """What the desktop app's Refresh does: pull from the cloud, or sync itself."""
    if cfg.CLOUD_SYNC:
        return {"sync": False, "log": False, "pull": True}
    return {"sync": True, "log": True, "pull": False}


CLOUD_BRANCH = "main"  # where the scheduled cloud run commits its data


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cfg.PROJECT_ROOT, capture_output=True, text=True, timeout=60
    )


def _last_line(result: subprocess.CompletedProcess) -> str:
    lines = (result.stderr or result.stdout).strip().splitlines()
    return lines[-1] if lines else "git error"


def pull_latest(attempts: int = 2) -> str:
    """Fast-forward to the data the cloud run committed. Never raises.

    ``fetch origin main`` + ``merge --ff-only origin/main`` instead of a bare
    ``git pull``: pull reads .git/FETCH_HEAD, which an editor's background
    auto-fetch (VS Code) can rewrite mid-pull ("Cannot fast-forward to
    multiple branches"). One retry covers any other transient failure. Only
    on the main branch: a feature branch must not silently absorb data commits.
    """
    try:
        branch = _git("rev-parse", "--abbrev-ref", "HEAD")
        if branch.returncode != 0:
            return "Pull: skipped — " + _last_line(branch)
        if branch.stdout.strip() != CLOUD_BRANCH:
            return f"Pull: skipped — on branch {branch.stdout.strip()!r}, not {CLOUD_BRANCH!r}"
        error = "git error"
        for _ in range(attempts):
            step = _git("fetch", "--quiet", "origin", CLOUD_BRANCH)
            if step.returncode == 0:
                step = _git("merge", "--ff-only", "--quiet", f"origin/{CLOUD_BRANCH}")
                if step.returncode == 0:
                    return "Pull: up to date with GitHub."
            error = _last_line(step)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Pull: skipped — {exc}"
    return "Pull: skipped — " + error


def sync_due(
    today: pd.Timestamp,
    fixture_dates: Iterable[pd.Timestamp],
    unlogged_dates: Iterable[pd.Timestamp],
) -> str | None:
    """Why the scheduled run should call the API today, or None to skip it.

    The free plan has 500 requests a month, so the daily cloud run only syncs
    when something can have changed: a fixture in the last few days (its result
    should be in), an upcoming game whose prediction isn't logged yet, or the
    weekly check that picks up reschedules and newly published fixtures.
    """
    today = today.normalize()
    if today.weekday() == cfg.SYNC_WEEKLY_WEEKDAY:
        return "weekly check"
    lookback = today - pd.Timedelta(days=cfg.SYNC_RESULTS_LOOKBACK_DAYS)
    if any(lookback <= d <= today for d in fixture_dates):
        return "results due"
    horizon = today + pd.Timedelta(days=cfg.SYNC_LOG_LOOKAHEAD_DAYS)
    if any(today < d <= horizon for d in unlogged_dates):
        return "upcoming game not logged yet"
    # No game known for the coming week (playoffs announced mid-week, a new season):
    # look every other day instead of waiting for Monday (bug hunt #28). About 15
    # extra syncs a month at most, well inside the free quota.
    week = today + pd.Timedelta(days=7)
    if not any(today <= d <= week for d in fixture_dates) and today.day_of_year % 2 == 0:
        return "no fixture known for the coming week"
    return None


def scheduled_sync_reason(today: pd.Timestamp | None = None) -> str | None:
    """sync_due() for the files on disk, with today in the league's time zone."""
    if today is None:
        today = pd.Timestamp.now(tz=cfg.SITE_TIMEZONE).tz_localize(None)
    fixtures, dates = load_fixtures_from_csv()
    logged = load_log()
    logged_keys = set(
        zip(
            pd.to_datetime(logged["fixture_date"], dayfirst=True),
            logged["home"],
            logged["away"],
            strict=True,
        )
    )
    unlogged = [
        d for f, d in zip(fixtures, dates, strict=True) if (d, f.home, f.away) not in logged_keys
    ]
    return sync_due(today, dates, unlogged)


def overdue_fixtures(
    today: pd.Timestamp | None = None, path: Path = cfg.UPCOMING_FIXTURES_CSV
) -> list[str]:
    """Games still listed as upcoming more than RESULTS_OVERDUE_DAYS after their date.

    Sync moves a played game from upcoming_fixtures.csv to all_fixtures.csv, so a game
    that stays behind means the results stopped arriving. Empty list = data is fresh.
    """
    if today is None:
        today = pd.Timestamp.now(tz=cfg.SITE_TIMEZONE).tz_localize(None)
    limit = today.normalize() - pd.Timedelta(days=cfg.RESULTS_OVERDUE_DAYS)
    fixtures, dates = load_fixtures_from_csv(path)
    return [
        f"{d:%d/%m/%Y} {f.home} - {f.away}"
        for f, d in zip(fixtures, dates, strict=True)
        if d < limit
    ]


def hours_since_last_sync() -> float:
    """Hours since update_site last synced or pulled (infinity if never)."""
    try:
        last = pd.Timestamp(cfg.LAST_SYNC_FILE.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return float("inf")
    return (pd.Timestamp.now() - last).total_seconds() / 3600

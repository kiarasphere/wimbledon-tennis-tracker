"""Map API-Tennis payloads into existing Tennis Tracker response shapes."""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from app import api_tennis_client as client
from app.country_codes import country_colour, to_iso3
from app.tennis_data import PlayerNotFoundError

logger = logging.getLogger(__name__)

STANDINGS_LIMIT = 50
COUNTRY_STANDINGS_LIMIT = 20
FIXTURE_LOOKBACK_DAYS = 14

ROUND_ORDER = [
    "Champion",
    "Final",
    "Semifinal",
    "Quarterfinal",
    "Round of 16",
    "Round of 32",
    "Round of 64",
    "Round of 128",
    "Other",
]

# Longer / more specific keys first — "final" must not match inside "semi-final".
ROUND_ALIASES = [
    ("quarter-final", "Quarterfinal"),
    ("quarterfinal", "Quarterfinal"),
    ("semi-final", "Semifinal"),
    ("semifinal", "Semifinal"),
    ("semi finals", "Semifinal"),
    ("round of 128", "Round of 128"),
    ("round of 64", "Round of 64"),
    ("round of 32", "Round of 32"),
    ("round of 16", "Round of 16"),
    ("1/32", "Round of 64"),
    ("1/16", "Round of 32"),
    ("1/8", "Round of 16"),
    ("1/4", "Quarterfinal"),
    ("1/2", "Semifinal"),
    ("eighth", "Round of 16"),
    ("r128", "Round of 128"),
    ("r64", "Round of 64"),
    ("r32", "Round of 32"),
    ("r16", "Round of 16"),
    ("qf", "Quarterfinal"),
    ("sf", "Semifinal"),
    ("final", "Final"),
    ("f", "Final"),
]


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None or value == "":
            return default
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(str(value).strip().replace(",", ""))
    except (TypeError, ValueError):
        return default


def _name_acronym(full_name: str | None) -> str | None:
    if not full_name:
        return None
    parts = [p for p in re.split(r"[\s\-]+", full_name.strip()) if p]
    if not parts:
        return None
    # Prefer surname token (last part); handle "Auger-Aliassime" / "de Minaur"
    surname = parts[-1]
    if len(parts) >= 2 and parts[-2].lower() in {"de", "van", "von", "di", "del", "da"}:
        surname = parts[-2] + parts[-1]
    acronym = re.sub(r"[^A-Za-z]", "", surname).upper()[:3]
    return acronym or None


def _parse_movement(movement: Any, position: int) -> int:
    if movement is None:
        return position
    text = str(movement).strip().lower()
    if text in {"", "same", "0"}:
        return position
    if text in {"up", "+"}:
        return max(1, position + 1)
    if text in {"down", "-"}:
        return max(1, position - 1)
    match = re.match(r"^([+-]?)(\d+)$", text)
    if match:
        sign, digits = match.groups()
        delta = int(digits)
        if sign == "-" or text.startswith("-") or text == f"down {digits}":
            return max(1, position + delta)  # moved down → started higher
        if sign == "+" or text.startswith("+"):
            return max(1, position + delta)
        # Bare number often means places moved up
        return max(1, position + delta)
    if text.startswith("up"):
        digits = re.sub(r"\D", "", text)
        return max(1, position + (int(digits) if digits else 1))
    if text.startswith("down"):
        digits = re.sub(r"\D", "", text)
        return max(1, position - (int(digits) if digits else 1))
    return position


def _ranking_context(tour: str, *, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    return {
        "year": today.year,
        "tournament_id": int(today.strftime("%Y%m%d")),
        "tournament_name": f"{tour} Rankings",
        "tournament_official_name": f"{tour} Singles Rankings",
        "country_name": None,
        "location": None,
        "surface": None,
        "event_name": f"{tour} Live Rankings",
        "date_start": today.isoformat(),
    }


def _map_standing(row: dict[str, Any]) -> dict[str, Any] | None:
    player_id = _safe_int(row.get("player_key"))
    if not player_id:
        return None
    position = _safe_int(row.get("place"), 0)
    if position <= 0:
        return None
    points = _safe_float(row.get("points"))
    position_start = _parse_movement(row.get("movement"), position)
    # Without historical points, approximate points_start from rank movement only.
    points_start = points
    full_name = (row.get("player") or "").strip() or None
    iso3 = to_iso3(row.get("country"))
    return {
        "position": position,
        "position_start": position_start,
        "player_id": player_id,
        "full_name": full_name,
        "name_acronym": _name_acronym(full_name),
        "country": iso3,
        "country_colour": country_colour(iso3),
        "photo_url": None,
        "points": points,
        "points_start": points_start,
    }


async def get_atp_rankings() -> dict[str, Any]:
    rows = await client.get_standings("ATP")
    standings = []
    for row in rows:
        mapped = _map_standing(row)
        if mapped:
            standings.append(mapped)
        if len(standings) >= STANDINGS_LIMIT:
            break
    return {"context": _ranking_context("ATP"), "standings": standings}


async def get_wta_rankings() -> dict[str, Any]:
    rows = await client.get_standings("WTA")
    standings = []
    for row in rows:
        mapped = _map_standing(row)
        if mapped:
            standings.append(mapped)
        if len(standings) >= STANDINGS_LIMIT:
            break
    ctx = _ranking_context("WTA")
    ctx["event_name"] = "WTA Live Rankings"
    return {"context": ctx, "standings": standings}


async def get_country_rankings() -> dict[str, Any]:
    rows = await client.get_standings("ATP")
    by_country: dict[str, dict[str, Any]] = {}
    for row in rows:
        mapped = _map_standing(row)
        if not mapped or not mapped.get("country"):
            continue
        code = mapped["country"]
        bucket = by_country.setdefault(
            code,
            {
                "country": code,
                "country_colour": mapped["country_colour"],
                "points": 0.0,
                "points_start": 0.0,
                "player_count": 0,
            },
        )
        bucket["points"] += mapped["points"]
        bucket["points_start"] += mapped["points_start"]
        bucket["player_count"] += 1

    ordered = sorted(by_country.values(), key=lambda c: (-c["points"], c["country"]))
    standings = []
    for idx, country in enumerate(ordered[:COUNTRY_STANDINGS_LIMIT], start=1):
        standings.append(
            {
                "position": idx,
                "position_start": idx,
                "country": country["country"],
                "country_colour": country["country_colour"],
                "points": country["points"],
                "points_start": country["points_start"],
                "player_count": country["player_count"],
            }
        )
    ctx = _ranking_context("ATP")
    ctx["event_name"] = "Country Rankings (ATP)"
    return {"context": ctx, "standings": standings}


def _tournament_tier_score(event_type_type: str | None, tournament_name: str | None) -> int:
    text = f"{event_type_type or ''} {tournament_name or ''}".lower()
    if "challenger" in text or "itf" in text:
        return 0
    if any(token in text for token in ("grand slam", "wimbledon", "roland garros", "us open", "australian open")):
        return 100
    if "atp 1000" in text or "masters 1000" in text or "masters" in text:
        return 90
    if "atp 500" in text or "500" in text:
        return 70
    if "atp 250" in text or "250" in text:
        return 50
    if "atp" in text and "singles" in text:
        return 40
    if "atp" in text:
        return 30
    return 10


def _normalize_round(raw: str | None) -> str:
    if not raw:
        return "Other"
    text = raw.strip().lower()
    for key, label in ROUND_ALIASES:
        if key in text:
            return label
    # "Tournament Name - Final" style
    tail = text.split("-")[-1].strip()
    for key, label in ROUND_ALIASES:
        if key in tail:
            return label
    if "final" in text and "semi" not in text and "quarter" not in text:
        return "Final"
    return "Other"


def _round_rank(label: str) -> int:
    try:
        return ROUND_ORDER.index(label)
    except ValueError:
        return len(ROUND_ORDER)


def _is_finished(match: dict[str, Any]) -> bool:
    status = str(match.get("event_status") or "").lower()
    winner = match.get("event_winner")
    return bool(winner) or status in {"finished", "ended", "retired", "walkover"}


def _format_scoreline(match: dict[str, Any], *, loser_perspective: bool = False) -> str | None:
    scores = match.get("scores") or []
    if not scores:
        final = match.get("event_final_result")
        return str(final) if final and str(final) not in {"-", ""} else None

    parts: list[str] = []
    first_is_winner = str(match.get("event_winner") or "") == "First Player"
    for set_row in scores:
        a = _safe_int(set_row.get("score_first"))
        b = _safe_int(set_row.get("score_second"))
        if loser_perspective:
            # Show score from loser's view relative to winner orientation
            if first_is_winner:
                parts.append(f"{b}-{a}")
            else:
                parts.append(f"{a}-{b}")
        else:
            if first_is_winner:
                parts.append(f"{a}-{b}")
            else:
                parts.append(f"{b}-{a}")
    return ", ".join(parts) if parts else None


def _surface_guess(tournament_name: str | None) -> str | None:
    text = (tournament_name or "").lower()
    if "wimbledon" in text or "halle" in text or "queen's" in text or "s-hertogenbosch" in text:
        return "Grass"
    if any(x in text for x in ("roland garros", "french open", "monte carlo", "rome", "madrid", "barcelona", "clay")):
        return "Clay"
    return "Hard"


def _pick_tournament(fixtures: list[dict[str, Any]]) -> tuple[str | None, list[dict[str, Any]]]:
    by_tournament: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for match in fixtures:
        key = str(match.get("tournament_key") or "")
        if not key:
            continue
        # Skip qualifications when possible
        if str(match.get("event_qualification") or "").lower() in {"true", "1", "yes"}:
            continue
        by_tournament[key].append(match)

    best_key: str | None = None
    best_score = -1
    for key, matches in by_tournament.items():
        sample = matches[0]
        tier = _tournament_tier_score(sample.get("event_type_type"), sample.get("tournament_name"))
        finished = [m for m in matches if _is_finished(m)]
        rounds = {_normalize_round(m.get("tournament_round")) for m in finished}
        progress = 0
        if "Final" in rounds or any(
            _normalize_round(m.get("tournament_round")) == "Final" for m in finished
        ):
            progress += 50
        progress += min(len(finished), 40)
        # Prefer finished finals
        has_final = any(_normalize_round(m.get("tournament_round")) == "Final" for m in finished)
        score = tier * 10 + progress + (100 if has_final else 0)
        if score > best_score:
            best_score = score
            best_key = key
    if best_key is None:
        return None, []
    return best_key, by_tournament[best_key]


def _build_results_table(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Furthest-round finishers for the selected tournament."""
    finished = [m for m in matches if _is_finished(m)]
    player_best: dict[int, dict[str, Any]] = {}

    def consider(player_id: int, full_name: str | None, logo: str | None, round_label: str, score: str | None, retired: bool, walkover: bool) -> None:
        if not player_id:
            return
        existing = player_best.get(player_id)
        if existing and _round_rank(existing["round_reached"]) <= _round_rank(round_label):
            return
        iso3 = None
        player_best[player_id] = {
            "player_id": player_id,
            "full_name": full_name,
            "name_acronym": _name_acronym(full_name),
            "country": iso3,
            "country_colour": None,
            "photo_url": logo,
            "round_reached": round_label,
            "score": score,
            "retired": retired,
            "walkover": walkover,
            "seed": None,
        }

    for match in finished:
        round_label = _normalize_round(match.get("tournament_round"))
        winner_side = str(match.get("event_winner") or "")
        status = str(match.get("event_status") or "").lower()
        retired = "retired" in status
        walkover = "walkover" in status or "w/o" in status
        first_id = _safe_int(match.get("first_player_key"))
        second_id = _safe_int(match.get("second_player_key"))
        first_name = match.get("event_first_player")
        second_name = match.get("event_second_player")
        score = _format_scoreline(match)

        if round_label == "Final":
            if winner_side == "First Player":
                consider(first_id, first_name, match.get("event_first_player_logo"), "Champion", score, False, False)
                consider(
                    second_id,
                    second_name,
                    match.get("event_second_player_logo"),
                    "Final",
                    None,
                    retired,
                    walkover,
                )
            elif winner_side == "Second Player":
                consider(second_id, second_name, match.get("event_second_player_logo"), "Champion", score, False, False)
                consider(
                    first_id,
                    first_name,
                    match.get("event_first_player_logo"),
                    "Final",
                    None,
                    retired,
                    walkover,
                )
            continue

        # Loser exits at this round; winner advances (tracked via later matches)
        if winner_side == "First Player":
            loser_id, loser_name, loser_logo = second_id, second_name, match.get("event_second_player_logo")
            winner_name = first_name
        elif winner_side == "Second Player":
            loser_id, loser_name, loser_logo = first_id, first_name, match.get("event_first_player_logo")
            winner_name = second_name
        else:
            continue

        loser_score = f"L {score} vs {winner_name}" if score else f"L vs {winner_name}"
        consider(loser_id, loser_name, loser_logo, round_label, loser_score, retired, walkover)

        # Also record winner at least as reaching this round if no better result yet
        if winner_side == "First Player":
            consider(first_id, first_name, match.get("event_first_player_logo"), round_label, score, False, False)
        else:
            consider(second_id, second_name, match.get("event_second_player_logo"), round_label, score, False, False)

    ordered = sorted(
        player_best.values(),
        key=lambda r: (_round_rank(r["round_reached"] or "Other"), r["full_name"] or ""),
    )
    results = []
    for idx, row in enumerate(ordered[:40], start=1):
        results.append({"position": idx, **row})
    return results


def _tournament_context(matches: list[dict[str, Any]]) -> dict[str, Any]:
    sample = matches[0] if matches else {}
    name = sample.get("tournament_name") or "Recent ATP Tournament"
    season = _safe_int(sample.get("tournament_season"), date.today().year)
    dates = sorted(m.get("event_date") for m in matches if m.get("event_date"))
    date_start = dates[0] if dates else date.today().isoformat()
    tournament_key = _safe_int(sample.get("tournament_key"), int(date.today().strftime("%Y%m%d")))
    return {
        "year": season if season > 2000 else date.today().year,
        "tournament_id": tournament_key,
        "tournament_name": name,
        "tournament_official_name": name,
        "country_name": None,
        "location": None,
        "surface": _surface_guess(name),
        "event_name": "Men's Singles",
        "date_start": date_start,
    }


async def _recent_atp_fixtures() -> list[dict[str, Any]]:
    today = date.today()
    start = today - timedelta(days=FIXTURE_LOOKBACK_DAYS)
    return await client.get_fixtures(
        date_start=start.isoformat(),
        date_stop=today.isoformat(),
        event_type_key=client.EVENT_TYPE_ATP_SINGLES,
    )


async def get_latest_results() -> dict[str, Any]:
    fixtures = await _recent_atp_fixtures()
    _key, matches = _pick_tournament(fixtures)
    if not matches:
        # Broader fallback without event type filter
        fixtures = await client.get_fixtures(
            date_start=(date.today() - timedelta(days=FIXTURE_LOOKBACK_DAYS)).isoformat(),
            date_stop=date.today().isoformat(),
        )
        atp_ish = [
            m
            for m in fixtures
            if "atp" in str(m.get("event_type_type") or "").lower()
            and "challenger" not in str(m.get("event_type_type") or "").lower()
        ]
        _key, matches = _pick_tournament(atp_ish or fixtures)
    results = _build_results_table(matches)
    return {"context": _tournament_context(matches), "results": results}


def _stat_value(statistics: list[dict[str, Any]], player_key: int, *names: str) -> Any:
    wanted = {n.lower() for n in names}
    for row in statistics or []:
        if _safe_int(row.get("player_key")) != player_key:
            continue
        name = str(row.get("stat_name") or "").lower()
        if name in wanted:
            return row.get("stat_value")
        for n in names:
            if n.lower() in name:
                return row.get("stat_value")
    return None


def _stat_pair(statistics: list[dict[str, Any]], player_key: int, *names: str) -> str:
    for row in statistics or []:
        if _safe_int(row.get("player_key")) != player_key:
            continue
        name = str(row.get("stat_name") or "").lower()
        if any(n.lower() in name for n in names):
            won = row.get("stat_won")
            total = row.get("stat_total")
            if won is not None and total is not None and str(total) != "":
                return f"{won}/{total}"
            value = row.get("stat_value")
            if value is not None:
                return str(value)
    return "0/0"


def _pct_stat(statistics: list[dict[str, Any]], player_key: int, *names: str) -> int:
    raw = _stat_value(statistics, player_key, *names)
    if raw is None:
        return 0
    text = str(raw).replace("%", "").strip()
    return _safe_int(text, 0)


def _player_side(match: dict[str, Any], side: str) -> dict[str, Any]:
    if side == "first":
        full_name = match.get("event_first_player")
        player_id = _safe_int(match.get("first_player_key"))
    else:
        full_name = match.get("event_second_player")
        player_id = _safe_int(match.get("second_player_key"))
    return {
        "player_id": player_id,
        "full_name": full_name,
        "name_acronym": _name_acronym(full_name),
        "country": None,
        "country_colour": None,
        "seed": None,
    }


def _build_sets(match: dict[str, Any]) -> list[dict[str, Any]]:
    scores = match.get("scores") or []
    first_won = str(match.get("event_winner") or "") == "First Player"
    sets: list[dict[str, Any]] = []
    for idx, row in enumerate(scores, start=1):
        a = _safe_int(row.get("score_first"))
        b = _safe_int(row.get("score_second"))
        winner_games = a if first_won else b
        runner_games = b if first_won else a
        # Heuristic: games > 7 or (7-6) implies tiebreak
        tiebreak = (winner_games == 7 and runner_games == 6) or (winner_games == 6 and runner_games == 7)
        sets.append(
            {
                "set": idx,
                "winner_games": winner_games,
                "runner_up_games": runner_games,
                "tiebreak": tiebreak,
                "winner_tb": 7 if tiebreak else None,
                "runner_up_tb": 5 if tiebreak else None,
            }
        )
    return sets


def _build_player_stats(statistics: list[dict[str, Any]], player_key: int) -> dict[str, Any]:
    return {
        "aces": _safe_int(_stat_value(statistics, player_key, "Aces")),
        "double_faults": _safe_int(_stat_value(statistics, player_key, "Double Faults", "Double faults")),
        "winners": _safe_int(_stat_value(statistics, player_key, "Winners")),
        "unforced_errors": _safe_int(_stat_value(statistics, player_key, "Unforced Errors", "Unforced errors")),
        "first_serve_pct": _pct_stat(
            statistics, player_key, "1st serve", "1st Serve Percentage", "1st serve %"
        ),
        "break_points_saved": _stat_pair(
            statistics, player_key, "Break points saved", "Break Points Saved", "Breakpoints saved"
        ),
    }


def _synthesize_highlights(match: dict[str, Any], score: str | None) -> list[dict[str, str]]:
    winner = match.get("event_first_player") if match.get("event_winner") == "First Player" else match.get(
        "event_second_player"
    )
    runner = match.get("event_second_player") if match.get("event_winner") == "First Player" else match.get(
        "event_first_player"
    )
    tournament = match.get("tournament_name") or "Tournament"
    highlights = [
        {
            "time": "Final",
            "description": f"{winner} defeated {runner} in the {tournament} final"
            + (f" ({score})" if score else "")
            + ".",
        }
    ]
    sets = match.get("scores") or []
    for idx, row in enumerate(sets, start=1):
        highlights.append(
            {
                "time": f"Set {idx}",
                "description": f"Set {idx}: {row.get('score_first')}-{row.get('score_second')}",
            }
        )
    return highlights[:6]


async def get_final_match() -> dict[str, Any]:
    fixtures = await _recent_atp_fixtures()
    _key, matches = _pick_tournament(fixtures)
    finished = [m for m in matches if _is_finished(m)]
    finalists = [
        m for m in finished if _normalize_round(m.get("tournament_round")) == "Final"
    ]
    match = finalists[-1] if finalists else (finished[-1] if finished else None)
    if match is None:
        raise ApiEmptyError("No recent finished matches available")

    winner_side = str(match.get("event_winner") or "First Player")
    winner = _player_side(match, "first" if winner_side == "First Player" else "second")
    runner = _player_side(match, "second" if winner_side == "First Player" else "first")
    score = _format_scoreline(match) or str(match.get("event_final_result") or "")
    stats_rows = match.get("statistics") or []
    ctx = _tournament_context(matches)
    surface = ctx.get("surface") or "Hard"
    return {
        "context": ctx,
        "match": {
            "tournament": ctx.get("tournament_name") or "ATP Tournament",
            "surface": surface,
            "date": match.get("event_date") or date.today().isoformat(),
            "venue": ctx.get("location") or ctx.get("tournament_name") or "Main Court",
            "duration_minutes": 0,
            "winner": winner,
            "runner_up": runner,
            "score": score,
            "sets": _build_sets(match),
            "stats": {
                "winner": _build_player_stats(stats_rows, winner["player_id"]),
                "runner_up": _build_player_stats(stats_rows, runner["player_id"]),
            },
            "highlights": _synthesize_highlights(match, score),
        },
    }


class ApiEmptyError(RuntimeError):
    """Raised when live data cannot be assembled from upstream fixtures."""


def _pick_season_stats(stats: list[dict[str, Any]]) -> dict[str, Any]:
    singles = [s for s in stats if str(s.get("type") or "").lower() == "singles"]
    pool = singles or stats
    if not pool:
        return {}
    # Prefer current calendar year, else latest season string
    year = str(date.today().year)
    for row in pool:
        if str(row.get("season")) == year:
            return row
    return sorted(pool, key=lambda r: str(r.get("season") or ""), reverse=True)[0]


async def get_player_season(player_id: int) -> dict[str, Any]:
    players = await client.get_players(player_id)
    if not players:
        raise PlayerNotFoundError(f"Player {player_id} not found")
    profile = players[0]
    full_name = profile.get("player_name") or None
    # Expand abbreviated names when possible remains as provided
    iso3 = to_iso3(profile.get("player_country"))
    season_stats = _pick_season_stats(profile.get("stats") or [])
    won = _safe_int(season_stats.get("matches_won"))
    lost = _safe_int(season_stats.get("matches_lost"))
    total = won + lost
    win_pct = round((won / total) * 100, 1) if total else 0.0
    titles = _safe_int(season_stats.get("titles"))

    today = date.today()
    # Fixtures window max ~15 days per API; fetch two windows if needed for trajectory
    windows = [
        (today - timedelta(days=14), today),
        (today - timedelta(days=28), today - timedelta(days=15)),
    ]
    fixtures: list[dict[str, Any]] = []
    for start, stop in windows:
        try:
            batch = await client.get_fixtures(
                date_start=start.isoformat(),
                date_stop=stop.isoformat(),
                player_key=player_id,
            )
            fixtures.extend(batch)
        except Exception:  # noqa: BLE001 — trajectory is best-effort
            logger.exception("Failed fixtures window for player %s", player_id)

    finished = [m for m in fixtures if _is_finished(m)]
    finished.sort(key=lambda m: str(m.get("event_date") or ""))

    trajectory: list[dict[str, Any]] = []
    best_result = None
    best_tournament = None
    best_rank = 999
    for idx, match in enumerate(finished, start=1):
        first_id = _safe_int(match.get("first_player_key"))
        won_match = (
            (match.get("event_winner") == "First Player" and first_id == player_id)
            or (match.get("event_winner") == "Second Player" and first_id != player_id)
        )
        opponent = (
            match.get("event_second_player")
            if first_id == player_id
            else match.get("event_first_player")
        )
        round_label = _normalize_round(match.get("tournament_round"))
        result = "Win" if won_match else (round_label if round_label != "Other" else "Loss")
        if won_match and round_label == "Final":
            result = "Champion"
        elif not won_match and round_label == "Final":
            result = "Runner-up"
        rank = _round_rank("Champion" if result == "Champion" else round_label)
        if rank < best_rank:
            best_rank = rank
            best_result = result if result in ROUND_ORDER or result in {"Champion", "Runner-up", "Win"} else round_label
            best_tournament = match.get("tournament_name")
        trajectory.append(
            {
                "round": idx,
                "tournament_id": _safe_int(match.get("tournament_key"), idx),
                "tournament_name": match.get("tournament_name"),
                "date_start": match.get("event_date"),
                "surface": _surface_guess(match.get("tournament_name")),
                "ranking_points": None,
                "ranking_position": _safe_int(season_stats.get("rank")) or None,
                "seed": None,
                "result": result,
                "opponent": opponent,
            }
        )

    ctx = _ranking_context("ATP")
    ctx["event_name"] = "Player Season"
    return {
        "context": ctx,
        "player": {
            "player_id": player_id,
            "full_name": full_name,
            "name_acronym": _name_acronym(full_name),
            "country": iso3,
            "country_colour": country_colour(iso3),
            "photo_url": profile.get("player_logo"),
        },
        "summary": {
            "titles": titles,
            "grand_slams": 0,
            "best_result": best_result,
            "best_result_tournament": best_tournament,
            "matches_won": won,
            "matches_lost": lost,
            "win_pct": win_pct,
        },
        "trajectory": trajectory,
    }

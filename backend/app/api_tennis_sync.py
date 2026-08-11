"""Map api-tennis.com payloads into Tennis Tracker snapshot / Pydantic shapes.

History fields (`position_start`, `points_start`) use provider `movement` for
rank delta when present; when prior points history is unavailable they are set
equal to the current values so the contract fields remain populated.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Any

from app.api_tennis_client import ApiTennisClient, ApiTennisError
from app.country_codes import country_colour, to_iso3
from app.env import get_env

# Observed Wimbledon keys — used only as discovery hints, not sole source.
_HINT_TOURNAMENT_KEYS = {
    "atp_singles": 2053,
    "wta_singles": 1379,
    "boys_singles": 2295,
    "girls_singles": 2296,
}

_ROUND_RANK = {
    "champion": 0,
    "winner": 0,
    "final": 1,
    "finals": 1,
    "semifinal": 2,
    "semi-final": 2,
    "semi finals": 2,
    "semifinals": 2,
    "quarterfinal": 3,
    "quarter-final": 3,
    "quarter finals": 3,
    "quarterfinals": 3,
    "round of 16": 4,
    "4th round": 4,
    "round of 32": 5,
    "3rd round": 5,
    "round of 64": 6,
    "2nd round": 6,
    "round of 128": 7,
    "1st round": 7,
}

_STAT_ALIASES = {
    "aces": "aces",
    "ace": "aces",
    "double faults": "double_faults",
    "double fault": "double_faults",
    "winners": "winners",
    "unforced errors": "unforced_errors",
    "1st serve percentage": "first_serve_pct",
    "1st serve %": "first_serve_pct",
    "first serve percentage": "first_serve_pct",
    "first serve %": "first_serve_pct",
    "break points saved": "break_points_saved",
    "break point saved": "break_points_saved",
}


def name_acronym(full_name: str | None) -> str | None:
    if not full_name:
        return None
    tokens = [t for t in re.split(r"\s+", full_name.strip()) if t]
    if not tokens:
        return None
    last = re.sub(r"[^A-Za-z]", "", tokens[-1])
    if not last:
        return None
    return last[:3].upper()


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_movement(raw: Any) -> int:
    if raw is None:
        return 0
    text = str(raw).strip()
    if not text or text in {"-", "—", "0", "same"}:
        return 0
    text = text.replace("↑", "+").replace("↓", "-")
    match = re.search(r"([+-]?\d+)", text)
    if not match:
        return 0
    return int(match.group(1))


def map_player_standing(row: dict[str, Any]) -> dict[str, Any]:
    position = _as_int(row.get("place") or row.get("position"), 0)
    movement = _parse_movement(row.get("movement"))
    # movement > 0 means climbed (was worse/higher number before).
    position_start = max(1, position + movement) if position else position
    points = _as_float(row.get("points"), 0.0)
    # Prior points history is not in get_standings; keep contract field = current.
    points_start = points
    country = to_iso3(row.get("country"))
    full_name = row.get("player") or row.get("full_name")
    player_id = _as_int(row.get("player_key") or row.get("player_id"), 0)
    photo_url = row.get("player_logo") or row.get("photo_url")
    return {
        "position": position,
        "position_start": position_start,
        "player_id": player_id,
        "full_name": full_name,
        "name_acronym": name_acronym(full_name if isinstance(full_name, str) else None),
        "country": country,
        "country_colour": country_colour(country),
        "photo_url": photo_url,
        "points": points,
        "points_start": points_start,
    }


def aggregate_country_standings(atp_standings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for row in atp_standings:
        code = row.get("country")
        if not code or code == "WLD":
            continue
        bucket = buckets.setdefault(
            code,
            {
                "country": code,
                "country_colour": row.get("country_colour") or country_colour(code),
                "points": 0.0,
                "points_start": 0.0,
                "player_count": 0,
            },
        )
        bucket["points"] += _as_float(row.get("points"))
        bucket["points_start"] += _as_float(row.get("points_start"), _as_float(row.get("points")))
        bucket["player_count"] += 1

    ordered = sorted(buckets.values(), key=lambda b: (-b["points"], b["country"]))
    result: list[dict[str, Any]] = []
    for idx, bucket in enumerate(ordered, start=1):
        result.append(
            {
                "position": idx,
                # No historical country table from provider; equal-current for contract.
                "position_start": idx,
                "country": bucket["country"],
                "country_colour": bucket["country_colour"],
                "points": bucket["points"],
                "points_start": bucket["points_start"],
                "player_count": bucket["player_count"],
            }
        )
    return result


_ROUND_ALIASES = {
    "final": "Final",
    "finals": "Final",
    "semifinal": "Semifinal",
    "semi-final": "Semifinal",
    "semi finals": "Semifinal",
    "semifinals": "Semifinal",
    "quarterfinal": "Quarterfinal",
    "quarter-final": "Quarterfinal",
    "quarter finals": "Quarterfinal",
    "quarterfinals": "Quarterfinal",
    "round of 16": "Round of 16",
    "4th round": "Round of 16",
    "round of 32": "Round of 32",
    "3rd round": "Round of 32",
    "round of 64": "Round of 64",
    "2nd round": "Round of 64",
    "round of 128": "Round of 128",
    "1st round": "Round of 128",
}


def _normalize_round(label: str | None) -> str | None:
    """Map provider round labels to canonical names.

    Accepts exact values (`Final`) and prefixed live forms such as
    `ATP Wimbledon - Final` / `… Final` (case-insensitive).
    """
    if not label:
        return None
    text = label.strip()
    key = text.lower()
    if key in _ROUND_ALIASES:
        return _ROUND_ALIASES[key]

    # Prefixed tournament forms: "ATP Wimbledon - Final"
    if " - " in key:
        suffix = key.rsplit(" - ", 1)[-1].strip()
        if suffix in _ROUND_ALIASES:
            return _ROUND_ALIASES[suffix]

    # Trailing token forms: "… Final", "… Semifinal" (longest match first)
    for alias_key, canonical in sorted(_ROUND_ALIASES.items(), key=lambda kv: -len(kv[0])):
        if key.endswith(" " + alias_key):
            return canonical

    return text


def _is_final_round(label: str | None) -> bool:
    return _normalize_round(label) == "Final"


def _round_rank(label: str | None) -> int:
    if not label:
        return 99
    normalized = _normalize_round(label) or label
    return _ROUND_RANK.get(normalized.lower(), 50)


def discover_wimbledon_tournament(
    tournaments: list[dict[str, Any]],
    *,
    prefer: str = "atp",
) -> dict[str, Any] | None:
    """Find a Wimbledon singles tournament; prefer ATP/WTA by `prefer`."""
    candidates: list[dict[str, Any]] = []
    for row in tournaments:
        name = " ".join(
            str(row.get(k) or "")
            for k in ("tournament_name", "tournament_name_official", "event_type_type")
        ).lower()
        if "wimbledon" not in name:
            continue
        # Skip doubles / mixed when singles is available.
        if "double" in name or "mixed" in name:
            continue
        candidates.append(row)

    if not candidates:
        return None

    def score(row: dict[str, Any]) -> tuple[int, int]:
        name = " ".join(
            str(row.get(k) or "")
            for k in ("tournament_name", "tournament_name_official", "event_type_type")
        ).lower()
        key = _as_int(row.get("tournament_key"), 0)
        tier = 5
        if prefer == "atp" and ("atp" in name or "men" in name) and "wta" not in name:
            tier = 0
        elif prefer == "wta" and ("wta" in name or "women" in name):
            tier = 0
        elif "singles" in name:
            tier = 1
        # Prefer known observed keys as a soft hint only.
        hint_bonus = 0 if key in _HINT_TOURNAMENT_KEYS.values() else 1
        return (tier, hint_bonus)

    candidates.sort(key=score)
    return candidates[0]


def build_season_context(
    tournament: dict[str, Any] | None,
    *,
    event_name: str | None = None,
    year_fallback: int | None = None,
) -> dict[str, Any]:
    year = year_fallback or date.today().year
    if tournament:
        season = tournament.get("tournament_season") or tournament.get("season")
        if season:
            year = _as_int(season, year)
        start = tournament.get("tournament_start") or tournament.get("date_start")
        location = tournament.get("tournament_location") or tournament.get("location")
        country_name = tournament.get("tournament_country") or tournament.get("country_name")
        surface = tournament.get("tournament_surface") or tournament.get("surface") or "Grass"
        name = tournament.get("tournament_name") or "Wimbledon"
        official = tournament.get("tournament_name_official") or name
        tournament_id = _as_int(tournament.get("tournament_key"), year * 10000 + 713)
        return {
            "year": year,
            "tournament_id": tournament_id,
            "tournament_name": name,
            "tournament_official_name": official,
            "country_name": country_name or "United Kingdom",
            "location": location or "London",
            "surface": surface,
            "event_name": event_name or "Post-Wimbledon Rankings",
            "date_start": start or f"{year}-07-13",
        }

    return {
        "year": year,
        "tournament_id": year * 10000 + 713,
        "tournament_name": "Wimbledon",
        "tournament_official_name": "The Championships, Wimbledon",
        "country_name": "United Kingdom",
        "location": "London",
        "surface": "Grass",
        "event_name": event_name or "Post-Wimbledon Rankings",
        "date_start": f"{year}-07-13",
    }


def _fixture_status_flags(fixture: dict[str, Any]) -> tuple[bool, bool]:
    status = " ".join(
        str(fixture.get(k) or "")
        for k in ("event_status", "event_status_info", "event_live")
    ).lower()
    retired = "retir" in status or "retired" in status
    walkover = "walkover" in status or "w/o" in status or "wo" == status.strip()
    return retired, walkover


def _best_result_for_player(
    fixtures: list[dict[str, Any]],
) -> dict[int, dict[str, Any]]:
    """Map player_id → best round reached + last loss score."""
    best: dict[int, dict[str, Any]] = {}

    for fixture in fixtures:
        round_label = _normalize_round(fixture.get("tournament_round"))
        winner_side = str(fixture.get("event_winner") or "").strip().lower()
        first_id = _as_int(fixture.get("first_player_key"))
        second_id = _as_int(fixture.get("second_player_key"))
        first_name = fixture.get("event_first_player")
        second_name = fixture.get("event_second_player")
        score = fixture.get("event_final_result")
        retired, walkover = _fixture_status_flags(fixture)
        first_logo = fixture.get("first_player_logo")
        second_logo = fixture.get("second_player_logo")

        participants = [
            (first_id, first_name, first_logo, "first"),
            (second_id, second_name, second_logo, "second"),
        ]
        for player_id, full_name, logo, side in participants:
            if not player_id:
                continue
            won = False
            if winner_side in {"first player", "first", "1"} and side == "first":
                won = True
            elif winner_side in {"second player", "second", "2"} and side == "second":
                won = True
            elif winner_side and full_name and winner_side == str(full_name).strip().lower():
                won = True

            if won and _is_final_round(round_label):
                reached = "Champion"
            elif won:
                # Still in tournament — treat as having reached this round at least.
                reached = round_label
            else:
                reached = round_label

            entry = best.get(player_id)
            rank = _round_rank("Champion" if reached == "Champion" else reached)
            if entry is None or rank < entry["_rank"]:
                opponent = second_name if side == "first" else first_name
                loss_score = None
                if not won and score:
                    loss_score = f"L {score} vs {opponent}" if opponent else f"L {score}"
                best[player_id] = {
                    "_rank": rank,
                    "player_id": player_id,
                    "full_name": full_name,
                    "name_acronym": name_acronym(full_name if isinstance(full_name, str) else None),
                    "photo_url": logo,
                    "round_reached": reached,
                    "score": None if won and reached == "Champion" else loss_score,
                    "retired": retired and not won,
                    "walkover": walkover and not won,
                    "seed": _as_int(fixture.get(f"event_{side}_player_seed"), 0) or None,
                    "country": None,
                    "country_colour": None,
                }
            # Champion score from final.
            if won and reached == "Champion" and score:
                best[player_id]["score"] = score
                best[player_id]["round_reached"] = "Champion"
                best[player_id]["_rank"] = 0

    return best


def map_tournament_results(
    fixtures: list[dict[str, Any]],
    *,
    standings_by_id: dict[int, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    standings_by_id = standings_by_id or {}
    best = _best_result_for_player(fixtures)
    rows = sorted(best.values(), key=lambda r: (r["_rank"], r["player_id"]))
    results: list[dict[str, Any]] = []
    for idx, row in enumerate(rows, start=1):
        standing = standings_by_id.get(row["player_id"], {})
        results.append(
            {
                "position": idx,
                "seed": row.get("seed"),
                "player_id": row["player_id"],
                "full_name": row.get("full_name") or standing.get("full_name"),
                "name_acronym": row.get("name_acronym") or standing.get("name_acronym"),
                "country": standing.get("country"),
                "country_colour": standing.get("country_colour"),
                "photo_url": row.get("photo_url") or standing.get("photo_url"),
                "round_reached": row.get("round_reached"),
                "score": row.get("score"),
                "retired": bool(row.get("retired")),
                "walkover": bool(row.get("walkover")),
            }
        )
    return results


def _parse_set_score(score_row: dict[str, Any], set_number: int) -> dict[str, Any]:
    # Provider scores[] typically: score_first, score_second, score_set (or similar).
    first = str(score_row.get("score_first") or score_row.get("first_player_score") or "0")
    second = str(score_row.get("score_second") or score_row.get("second_player_score") or "0")

    def split_tb(raw: str) -> tuple[int, int | None]:
        # e.g. "7" or "7(7)" or "6"
        match = re.match(r"(\d+)\s*(?:\((\d+)\))?", raw.strip())
        if not match:
            return _as_int(raw), None
        games = int(match.group(1))
        tb = int(match.group(2)) if match.group(2) is not None else None
        return games, tb

    first_games, first_tb = split_tb(first)
    second_games, second_tb = split_tb(second)
    tiebreak = first_tb is not None or second_tb is not None or (
        {first_games, second_games} == {6, 7} or {first_games, second_games} == {7, 6}
    )
    return {
        "set": set_number,
        "first_games": first_games,
        "second_games": second_games,
        "tiebreak": tiebreak,
        "first_tb": first_tb,
        "second_tb": second_tb,
    }


def _extract_stat_pair(statistics: list[dict[str, Any]], player_names: tuple[str, str]) -> dict[str, dict[str, Any]]:
    """Build winner/runner_up style bags keyed by player full name."""
    by_name: dict[str, dict[str, Any]] = defaultdict(dict)
    for stat in statistics or []:
        label = str(stat.get("stat_name") or stat.get("type") or "").strip().lower()
        field = _STAT_ALIASES.get(label)
        if not field:
            continue
        # Common shapes: player names as keys, or first/second player values.
        for name in player_names:
            if not name:
                continue
            if name in stat:
                by_name[name][field] = stat[name]
            elif name.lower() in {str(k).lower(): k for k in stat}:
                key = {str(k).lower(): k for k in stat}[name.lower()]
                by_name[name][field] = stat[key]

        if "stat_value" in stat and "player_name" in stat:
            by_name[str(stat["player_name"])][field] = stat["stat_value"]
        if "first_player" in stat or "second_player" in stat:
            if player_names[0]:
                by_name[player_names[0]][field] = stat.get("first_player")
            if player_names[1]:
                by_name[player_names[1]][field] = stat.get("second_player")

    return by_name


def _default_match_stats() -> dict[str, Any]:
    return {
        "aces": 0,
        "double_faults": 0,
        "winners": 0,
        "unforced_errors": 0,
        "first_serve_pct": 0,
        "break_points_saved": "0/0",
    }


def _coerce_player_stats(raw: dict[str, Any] | None) -> dict[str, Any]:
    base = _default_match_stats()
    if not raw:
        return base
    base["aces"] = _as_int(raw.get("aces"))
    base["double_faults"] = _as_int(raw.get("double_faults"))
    base["winners"] = _as_int(raw.get("winners"))
    base["unforced_errors"] = _as_int(raw.get("unforced_errors"))
    pct = raw.get("first_serve_pct")
    if isinstance(pct, str) and pct.endswith("%"):
        base["first_serve_pct"] = _as_int(pct.rstrip("%"))
    else:
        base["first_serve_pct"] = _as_int(pct)
    bps = raw.get("break_points_saved")
    base["break_points_saved"] = str(bps) if bps is not None else "0/0"
    return base


def map_final_match(
    fixtures: list[dict[str, Any]],
    *,
    context: dict[str, Any],
    standings_by_id: dict[int, dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    standings_by_id = standings_by_id or {}
    final_fixture = None
    for fixture in fixtures:
        if _is_final_round(fixture.get("tournament_round")):
            final_fixture = fixture
            break
    if final_fixture is None:
        return None

    first_id = _as_int(final_fixture.get("first_player_key"))
    second_id = _as_int(final_fixture.get("second_player_key"))
    first_name = final_fixture.get("event_first_player")
    second_name = final_fixture.get("event_second_player")
    winner_side = str(final_fixture.get("event_winner") or "").strip().lower()

    first_is_winner = winner_side in {"first player", "first", "1"} or (
        first_name and winner_side == str(first_name).strip().lower()
    )
    if not first_is_winner and winner_side in {"second player", "second", "2"}:
        first_is_winner = False
    elif not winner_side:
        # Fall back to event_final_result presence; default first player.
        first_is_winner = True

    def profile(player_id: int, full_name: Any, seed_key: str) -> dict[str, Any]:
        standing = standings_by_id.get(player_id, {})
        name = full_name or standing.get("full_name")
        return {
            "player_id": player_id,
            "full_name": name,
            "name_acronym": name_acronym(name if isinstance(name, str) else None)
            or standing.get("name_acronym"),
            "country": standing.get("country"),
            "country_colour": standing.get("country_colour"),
            "seed": _as_int(final_fixture.get(seed_key), 0) or standing.get("position") or None,
        }

    winner = profile(first_id, first_name, "event_first_player_seed") if first_is_winner else profile(
        second_id, second_name, "event_second_player_seed"
    )
    runner_up = profile(second_id, second_name, "event_second_player_seed") if first_is_winner else profile(
        first_id, first_name, "event_first_player_seed"
    )

    sets_raw = final_fixture.get("scores") or []
    sets: list[dict[str, Any]] = []
    for i, score_row in enumerate(sets_raw, start=1):
        parsed = _parse_set_score(score_row, i)
        if first_is_winner:
            sets.append(
                {
                    "set": i,
                    "winner_games": parsed["first_games"],
                    "runner_up_games": parsed["second_games"],
                    "tiebreak": parsed["tiebreak"],
                    "winner_tb": parsed["first_tb"],
                    "runner_up_tb": parsed["second_tb"],
                }
            )
        else:
            sets.append(
                {
                    "set": i,
                    "winner_games": parsed["second_games"],
                    "runner_up_games": parsed["first_games"],
                    "tiebreak": parsed["tiebreak"],
                    "winner_tb": parsed["second_tb"],
                    "runner_up_tb": parsed["first_tb"],
                }
            )

    stats_by_name = _extract_stat_pair(
        final_fixture.get("statistics") or [],
        (str(first_name or ""), str(second_name or "")),
    )
    winner_name = str(winner.get("full_name") or "")
    runner_name = str(runner_up.get("full_name") or "")
    winner_stats = _coerce_player_stats(stats_by_name.get(winner_name))
    runner_stats = _coerce_player_stats(stats_by_name.get(runner_name))
    # Also try first/second orientation if names did not match.
    if winner_stats == _default_match_stats() and stats_by_name:
        if first_is_winner:
            winner_stats = _coerce_player_stats(stats_by_name.get(str(first_name or "")))
            runner_stats = _coerce_player_stats(stats_by_name.get(str(second_name or "")))
        else:
            winner_stats = _coerce_player_stats(stats_by_name.get(str(second_name or "")))
            runner_stats = _coerce_player_stats(stats_by_name.get(str(first_name or "")))

    duration = _as_int(final_fixture.get("event_duration_minutes") or final_fixture.get("duration_minutes"), 0)
    year = context.get("year")
    tournament_name = context.get("tournament_name") or "Wimbledon"
    return {
        "tournament": f"{tournament_name} {year}" if year else str(tournament_name),
        "surface": context.get("surface") or "Grass",
        "date": final_fixture.get("event_date") or context.get("date_start") or "",
        "venue": final_fixture.get("event_stadium")
        or final_fixture.get("venue")
        or "Centre Court, All England Club",
        "duration_minutes": duration,
        "winner": winner,
        "runner_up": runner_up,
        "score": final_fixture.get("event_final_result") or "",
        "sets": sets,
        "stats": {"winner": winner_stats, "runner_up": runner_stats},
        "highlights": [],  # provider does not supply narrative highlights
    }


def map_player_season(
    player_payload: dict[str, Any] | None,
    *,
    standing: dict[str, Any] | None = None,
    context: dict[str, Any],
    fixtures: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    standing = standing or {}
    player_payload = player_payload or {}
    player_id = _as_int(
        player_payload.get("player_key") or standing.get("player_id"),
        0,
    )
    full_name = player_payload.get("player_name") or standing.get("full_name")
    country = to_iso3(player_payload.get("player_country")) or standing.get("country")
    photo = player_payload.get("player_logo") or standing.get("photo_url")

    stats = player_payload.get("stats") or player_payload.get("player_stats") or []
    titles = 0
    matches_won = 0
    matches_lost = 0
    if isinstance(stats, list):
        for block in stats:
            season = str(block.get("season") or block.get("year") or "")
            if season and str(context.get("year")) not in season:
                continue
            titles = max(titles, _as_int(block.get("titles") or block.get("tournaments_won")))
            matches_won = max(matches_won, _as_int(block.get("matches_won") or block.get("wins")))
            matches_lost = max(matches_lost, _as_int(block.get("matches_lost") or block.get("losses")))
    elif isinstance(stats, dict):
        titles = _as_int(stats.get("titles"))
        matches_won = _as_int(stats.get("matches_won") or stats.get("wins"))
        matches_lost = _as_int(stats.get("matches_lost") or stats.get("losses"))

    total = matches_won + matches_lost
    win_pct = round((matches_won / total) * 100, 1) if total else 0.0

    trajectory: list[dict[str, Any]] = []
    if fixtures:
        best = _best_result_for_player(fixtures).get(player_id)
        if best:
            trajectory.append(
                {
                    "round": 1,
                    "tournament_id": context.get("tournament_id"),
                    "tournament_name": context.get("tournament_name"),
                    "date_start": context.get("date_start"),
                    "surface": context.get("surface"),
                    "ranking_points": standing.get("points"),
                    "ranking_position": standing.get("position"),
                    "seed": best.get("seed"),
                    "result": best.get("round_reached"),
                    "opponent": None,
                }
            )

    best_result = trajectory[0]["result"] if trajectory else None
    return {
        "player": {
            "player_id": player_id,
            "full_name": full_name,
            "name_acronym": name_acronym(full_name if isinstance(full_name, str) else None),
            "country": country,
            "country_colour": country_colour(country) if isinstance(country, str) else None,
            "photo_url": photo,
        },
        "summary": {
            "titles": titles,
            "grand_slams": 1 if best_result == "Champion" else 0,
            "best_result": best_result,
            "best_result_tournament": context.get("tournament_name") if best_result else None,
            "matches_won": matches_won,
            "matches_lost": matches_lost,
            "win_pct": win_pct,
        },
        "trajectory": trajectory,
    }


def _fixture_date_window(tournament: dict[str, Any] | None) -> tuple[str, str]:
    start = get_env("API_TENNIS_FIXTURE_DATE_START")
    stop = get_env("API_TENNIS_FIXTURE_DATE_STOP")
    if start and stop:
        return start, stop
    if tournament:
        t_start = tournament.get("tournament_start") or tournament.get("date_start")
        t_end = tournament.get("tournament_end") or tournament.get("date_stop")
        if t_start and t_end:
            return str(t_start)[:10], str(t_end)[:10]
    year = date.today().year
    # Typical Wimbledon fortnight; override via env when syncing other seasons.
    return f"{year}-06-29", f"{year}-07-14"


class TennisSnapshotSync:
    """Fetch a minimal live dataset and assemble the frontend snapshot payload."""

    def __init__(self, client: ApiTennisClient) -> None:
        self.client = client

    def build_snapshot(self, *, max_player_profiles: int = 4) -> dict[str, Any]:
        atp_raw = self.client.get_standings("ATP")
        wta_raw = self.client.get_standings("WTA")
        tournaments = self.client.get_tournaments()

        atp_tournament = discover_wimbledon_tournament(tournaments, prefer="atp")
        context = build_season_context(atp_tournament, event_name="Post-Wimbledon Rankings")

        atp_standings = [map_player_standing(row) for row in atp_raw][:20]
        wta_standings = [map_player_standing(row) for row in wta_raw][:15]
        country_standings = aggregate_country_standings(atp_standings)

        date_start, date_stop = _fixture_date_window(atp_tournament)
        tournament_key = (
            atp_tournament.get("tournament_key") if atp_tournament else _HINT_TOURNAMENT_KEYS["atp_singles"]
        )
        fixtures = self.client.get_fixtures(
            date_start=date_start,
            date_stop=date_stop,
            tournament_key=tournament_key,
        )

        standings_by_id = {s["player_id"]: s for s in atp_standings + wta_standings}
        # Enrich from fixture logos when standings lack photos.
        for fixture in fixtures:
            for key_field, logo_field in (
                ("first_player_key", "first_player_logo"),
                ("second_player_key", "second_player_logo"),
            ):
                pid = _as_int(fixture.get(key_field))
                if pid in standings_by_id and not standings_by_id[pid].get("photo_url"):
                    standings_by_id[pid]["photo_url"] = fixture.get(logo_field)

        results = map_tournament_results(fixtures, standings_by_id=standings_by_id)
        final_match = map_final_match(fixtures, context=context, standings_by_id=standings_by_id)
        if final_match is None:
            raise ApiTennisError(
                "No Final-round fixture found for Wimbledon in the configured date window"
            )

        profile_ids: list[int] = []
        for pid in (
            final_match["winner"]["player_id"],
            final_match["runner_up"]["player_id"],
        ):
            if pid and pid not in profile_ids:
                profile_ids.append(pid)
        for standing in atp_standings:
            if standing["player_id"] not in profile_ids:
                profile_ids.append(standing["player_id"])
            if len(profile_ids) >= max_player_profiles:
                break

        player_seasons: dict[str, Any] = {}
        for pid in profile_ids:
            payload_list = self.client.get_players(pid)
            player_row = payload_list[0] if payload_list else None
            season = map_player_season(
                player_row,
                standing=standings_by_id.get(pid),
                context=context,
                fixtures=fixtures,
            )
            player_seasons[str(pid)] = {"context": context, **season}

        atp_profiles = {
            str(s["player_id"]): {
                "player_id": s["player_id"],
                "full_name": s["full_name"],
                "name_acronym": s["name_acronym"],
                "country": s["country"],
                "country_colour": s["country_colour"],
                "photo_url": s["photo_url"],
            }
            for s in atp_standings
        }

        return {
            "atpRankings": {"context": context, "standings": atp_standings},
            "wtaRankings": {
                "context": {**context, "event_name": "WTA Post-Wimbledon Rankings"},
                "standings": wta_standings,
            },
            "countryRankings": {
                "context": {**context, "event_name": "Country Rankings (ATP)"},
                "standings": country_standings,
            },
            "latestResults": {
                "context": {
                    **context,
                    "event_name": "Men's Singles",
                    "date_start": final_match.get("date") or context.get("date_start"),
                },
                "results": results,
            },
            "finalMatch": {"context": context, "match": final_match},
            "playerSeasons": player_seasons,
            "atpPlayerProfiles": atp_profiles,
            "context": context,
        }

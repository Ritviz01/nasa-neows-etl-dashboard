from datetime import date, timedelta
import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

NASA_NEO_FEED_URL = "https://api.nasa.gov/neo/rest/v1/feed"
MAX_FEED_DAYS = 7


def get_connection() -> psycopg.Connection:
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "neondb"),
        user=os.getenv("DB_USER", "neondb_owner"),
        password=os.getenv("DB_PASSWORD", ""),
        sslmode="require",
    )


def _to_float(value, default: float = 0.0) -> float:
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _validate_date_window(start_date: str, end_date: str) -> tuple[date, date]:
    s_dt = date.fromisoformat(start_date)
    e_dt = date.fromisoformat(end_date)
    if e_dt < s_dt:
        raise ValueError(f"end_date ({end_date}) cannot be earlier than start_date ({start_date}).")
    if (e_dt - s_dt).days > MAX_FEED_DAYS:
        raise ValueError(
            f"NASA NeoWs feed allows at most {MAX_FEED_DAYS} days per request "
            f"(got {(e_dt - s_dt).days} days between {start_date} and {end_date})."
        )
    return s_dt, e_dt


def _extract_nasa_error(resp: requests.Response) -> str:
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            return str(
                payload.get("error_message")
                or payload.get("message")
                or payload.get("code")
                or resp.text
            )
    except ValueError:
        pass
    return resp.text.strip() or f"HTTP {resp.status_code}"


def fetch_and_clean_neos(start_date: str, end_date: str) -> list[tuple]:
    _validate_date_window(start_date, end_date)

    api_key = os.getenv("NASA_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("NASA_API_KEY is missing in .env")

    resp = requests.get(
        NASA_NEO_FEED_URL,
        params={
            "start_date": start_date,
            "end_date": end_date,
            "api_key": api_key,
        },
        timeout=20,
    )
    if not resp.ok:
        detail = _extract_nasa_error(resp)
        raise requests.HTTPError(
            f"{resp.status_code} NASA NeoWs API error for {start_date} to {end_date}: {detail}",
            response=resp,
        )

    payload = resp.json()

    neo_by_date = payload.get("near_earth_objects", {})
    cleaned_map: dict[tuple[str, str], tuple] = {}

    for approach_dt, items in neo_by_date.items():
        for obj in items:
            neo_id = str(obj.get("id") or "").strip()
            if not neo_id:
                continue

            raw_name = str(obj.get("name") or f"NEO-{neo_id}").strip()
            neo_name = raw_name.strip("()")
            is_hazardous = bool(obj.get("is_potentially_hazardous_asteroid", False))

            meters = (
                obj.get("estimated_diameter", {})
                .get("meters", {})
            )
            d_min = max(0.0, _to_float(meters.get("estimated_diameter_min"), 0.0))
            d_max = max(d_min, _to_float(meters.get("estimated_diameter_max"), d_min))

            approaches = obj.get("close_approach_data") or []
            matched = next(
                (a for a in approaches if a.get("close_approach_date") == approach_dt),
                approaches[0] if approaches else {},
            )

            vel_kmh = max(
                0.0,
                _to_float(
                    (matched.get("relative_velocity") or {}).get("kilometers_per_hour"),
                    0.0,
                ),
            )
            miss_km = max(
                0.0,
                _to_float(
                    (matched.get("miss_distance") or {}).get("kilometers"),
                    0.0,
                ),
            )
            jpl_url = str(obj.get("nasa_jpl_url") or "").strip() or None

            key = (neo_id, approach_dt)
            cleaned_map[key] = (
                neo_id,
                approach_dt,
                neo_name,
                is_hazardous,
                round(d_min, 2),
                round(d_max, 2),
                round(vel_kmh, 2),
                round(miss_km, 2),
                jpl_url,
            )

    return list(cleaned_map.values())


def run_nasa_etl(start_date: str | None = None, end_date: str | None = None) -> dict:
    today = date.today()
    s_date = start_date or (today - timedelta(days=2)).isoformat()
    e_date = end_date or today.isoformat()

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ops.fetch_runs (start_date, end_date, status)
                VALUES (%s, %s, 'RUNNING')
                RETURNING run_id;
                """,
                (s_date, e_date),
            )
            run_id = int(cur.fetchone()[0])
        conn.commit()

        try:
            rows = fetch_and_clean_neos(s_date, e_date)

            with conn.cursor() as cur:
                if rows:
                    cur.executemany(
                        """
                        INSERT INTO analytics.near_earth_objects (
                            neo_id, approach_date, neo_name, is_hazardous,
                            est_diameter_min_m, est_diameter_max_m,
                            velocity_kmh, miss_distance_km, nasa_jpl_url, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                        ON CONFLICT (neo_id, approach_date) DO UPDATE SET
                            neo_name = EXCLUDED.neo_name,
                            is_hazardous = EXCLUDED.is_hazardous,
                            est_diameter_min_m = EXCLUDED.est_diameter_min_m,
                            est_diameter_max_m = EXCLUDED.est_diameter_max_m,
                            velocity_kmh = EXCLUDED.velocity_kmh,
                            miss_distance_km = EXCLUDED.miss_distance_km,
                            nasa_jpl_url = EXCLUDED.nasa_jpl_url,
                            updated_at = NOW();
                        """,
                        rows,
                    )

                cur.execute(
                    """
                    UPDATE ops.fetch_runs
                    SET fetched_count = %s,
                        loaded_count = %s,
                        status = 'SUCCESS',
                        finished_at = NOW()
                    WHERE run_id = %s;
                    """,
                    (len(rows), len(rows), run_id),
                )
            conn.commit()
            return {
                "run_id": run_id,
                "start_date": s_date,
                "end_date": e_date,
                "loaded_count": len(rows),
                "status": "SUCCESS",
            }
        except Exception as exc:
            conn.rollback()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE ops.fetch_runs
                    SET status = 'FAILED',
                        error_message = %s,
                        finished_at = NOW()
                    WHERE run_id = %s;
                    """,
                    (str(exc), run_id),
                )
            conn.commit()
            raise


if __name__ == "__main__":
    result = run_nasa_etl("2026-12-05", "2026-12-11")
    print(result)
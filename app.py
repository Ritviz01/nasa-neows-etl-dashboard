from datetime import date, timedelta
from flask import Flask, jsonify, redirect, render_template, request, url_for
from src.nasa_etl import MAX_FEED_DAYS, get_connection, run_nasa_etl

app = Flask(__name__)


def get_dashboard_payload() -> dict:
    with get_connection() as conn:
        with conn.cursor() as cur:
            # 4 KPIs: COUNT, COUNT WHERE is_hazardous, MAX velocity, MIN miss distance
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_neos,
                    COUNT(*) FILTER (WHERE is_hazardous) AS hazardous_count,
                    COALESCE(MAX(velocity_kmh), 0) AS peak_velocity,
                    COALESCE(MIN(miss_distance_km), 0) AS closest_miss
                FROM analytics.near_earth_objects;
                """
            )
            total_neos, hazardous_count, peak_velocity, closest_miss = cur.fetchone()

            # Bar chart: GROUP BY approach_date
            cur.execute(
                """
                SELECT
                    approach_date::text,
                    COUNT(*) AS neo_count
                FROM analytics.near_earth_objects
                GROUP BY approach_date
                ORDER BY approach_date ASC;
                """
            )
            date_rows = cur.fetchall()

            # Donut chart: GROUP BY is_hazardous
            cur.execute(
                """
                SELECT
                    is_hazardous,
                    COUNT(*) AS grp_count
                FROM analytics.near_earth_objects
                GROUP BY is_hazardous;
                """
            )
            hazard_counts = {bool(r[0]): int(r[1] or 0) for r in cur.fetchall()}
            safe_count = hazard_counts.get(False, 0)
            haz_count = hazard_counts.get(True, 0)

            # NEO table from analytics.near_earth_objects
            cur.execute(
                """
                SELECT
                    neo_id,
                    neo_name,
                    approach_date::text,
                    est_diameter_max_m,
                    velocity_kmh,
                    miss_distance_km,
                    is_hazardous,
                    nasa_jpl_url
                FROM analytics.near_earth_objects
                ORDER BY approach_date DESC, velocity_kmh DESC
                LIMIT 50;
                """
            )
            objects = [
                {
                    "neo_id": r[0],
                    "neo_name": r[1],
                    "approach_date": r[2],
                    "dia_m": float(r[3] or 0),
                    "speed_kmh": float(r[4] or 0),
                    "miss_km": float(r[5] or 0),
                    "is_hazardous": bool(r[6]),
                    "jpl_url": r[7],
                }
                for r in cur.fetchall()
            ]

            # Recent runs from ops.fetch_runs
            cur.execute(
                """
                SELECT
                    run_id,
                    start_date::text,
                    end_date::text,
                    fetched_count,
                    loaded_count,
                    status,
                    started_at::text
                FROM ops.fetch_runs
                ORDER BY run_id DESC
                LIMIT 10;
                """
            )
            runs = [
                {
                    "run_id": int(r[0]),
                    "start_date": r[1],
                    "end_date": r[2],
                    "fetched": int(r[3] or 0),
                    "loaded": int(r[4] or 0),
                    "status": r[5],
                    "started_at": r[6],
                }
                for r in cur.fetchall()
            ]

    total_int = int(total_neos or 0)
    haz_int = int(hazardous_count or 0)
    safe_pct = round((safe_count / total_int) * 100) if total_int > 0 else 0
    latest_run = runs[0] if runs else None

    return {
        "kpis": {
            "total_neos": total_int,
            "hazardous": haz_int,
            "peak_velocity": float(peak_velocity or 0),
            "closest_miss": float(closest_miss or 0),
        },
        "bar_chart": {
            "full_dates": [r[0] for r in date_rows],
            "labels": [r[0][5:] for r in date_rows],
            "values": [int(r[1] or 0) for r in date_rows],
        },
        "donut_chart": {
            "safe_count": safe_count,
            "haz_count": haz_count,
            "safe_pct": safe_pct,
        },
        "objects": objects,
        "runs": runs,
        "latest_run": latest_run,
    }


@app.route("/")
def index():
    today = date.today()
    default_start = (today - timedelta(days=2)).isoformat()
    default_end = today.isoformat()
    sync_error = request.args.get("error")
    payload = get_dashboard_payload()
    return render_template(
        "index.html",
        data=payload,
        default_start=default_start,
        default_end=default_end,
        sync_error=sync_error,
    )


@app.route("/sync", methods=["POST"])
def sync_data():
    start_date = request.form.get("start_date") or None
    end_date = request.form.get("end_date") or None
    try:
        if start_date and end_date:
            s_dt = date.fromisoformat(start_date)
            e_dt = date.fromisoformat(end_date)
            if e_dt < s_dt:
                return redirect(url_for("index", error="End date cannot be earlier than Start date."))
            if (e_dt - s_dt).days > MAX_FEED_DAYS:
                return redirect(
                    url_for(
                        "index",
                        error=f"NASA NeoWs feed allows a maximum {MAX_FEED_DAYS}-day range per request.",
                    )
                )
        run_nasa_etl(start_date=start_date, end_date=end_date)
        return redirect(url_for("index"))
    except Exception as exc:
        return redirect(url_for("index", error=str(exc)))


@app.route("/api/neos")
def api_neos():
    return jsonify(get_dashboard_payload())


if __name__ == "__main__":
    app.run(debug=True, port=5000)
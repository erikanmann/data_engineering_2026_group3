"""
DAG elering_dbt_pipeline: loads Elering data into bronze, checks bronze and builds silver and gold with dbt.

Layers
- bronze: raw tables from sql_raw/create_tables.sql (public schema).
    * weather tables (observations, stations, station_observations) are loaded by the DAG
      load_raw_data in pipeline.py
    * electricity_price_data and electricity_system_data are loaded by this DAG
- silver: dbt models/staging (schema silver)
- gold:   dbt models/marts, star schema from Project 1 (schema gold)

Pipeline (runs at minute 15, after load_raw_data has stored the weather of the hour)
    fetch_elering_price  -> store_elering_price  -> check_elering_price  -+
    fetch_elering_system -> store_elering_system -> check_elering_system -+-> dbt_deps -> test_bronze
                                                    check_weather --------+   -> run_silver -> test_silver
                                                                              -> run_gold -> test_gold

Idempotency
- Elering requests use the run's data interval plus a 48 h overlap (actual solar production
  is published about a day late), so re-running a run requests the same window.
- Every insert is an upsert on the primary key (timestamp), so re-runs never create duplicates
  and values corrected by Elering are updated.
- dbt: silver models and dimensions are fully rebuilt each run; the facts are incremental
  with delete+insert on their grain, so re-running gives the same result.

Data quality
- After the loads a check task per source queries bronze (row counts, nulls, ranges, recency)
  and raises an error if a check fails. dbt only runs when all checks pass.
- dbt tests run after every layer, so bad data stops the pipeline as early as possible.
"""
from datetime import datetime, timedelta, timezone
import json

import pendulum
import requests
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
import xml.etree.ElementTree as ET

CONNECTION_ID = "project_db"

EST_WEATHER_API = "https://www.ilmateenistus.ee/ilma_andmed/xml/observations.php"
ELERING_API = "https://dashboard.elering.ee/api"
ELERING_PRICE_ENDPOINT = f"{ELERING_API}/nps/price"
ELERING_SYSTEM_ENDPOINT = f"{ELERING_API}/system/with-plan"
# Actual solar production is published about a day late, so every run re-requests the last 48 h.
ELERING_OVERLAP = timedelta(hours=48)
REQUEST_TIMEOUT = 30

DBT_DIR = "/dbt"
# In dbt 1.8 --project-dir / --profiles-dir follow the subcommand.
DBT_FLAGS = f"--no-use-colors --project-dir {DBT_DIR} --profiles-dir {DBT_DIR}"

default_args = {
    "owner": "airflow",
    "retries": 2,
    "retry_delay": timedelta(seconds=30),
}


# ---------- helpers ----------

def _utc(ts):
    """Unix seconds -> UTC datetime without time zone (date_and_time columns are TIMESTAMP)."""
    return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)


def _naive_utc(dt):
    return dt.in_timezone("UTC").replace(tzinfo=None)


# ---------- Elering ----------

def fetch_elering(endpoint, **context):
    fmt = "%Y-%m-%dT%H:%M:%S.000Z"
    start = (context["data_interval_start"] - ELERING_OVERLAP).in_timezone("UTC").strftime(fmt)
    end = context["data_interval_end"].in_timezone("UTC").strftime(fmt)

    response = requests.get(endpoint, params={"start": start, "end": end}, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    body = response.json()
    if not body.get("success"):
        raise ValueError(f"Elering returned success=false for {endpoint}: {body}")
    print(f"Fetched {endpoint} for {start} - {end}")
    return body["data"]


def store_elering_price(**context):
    data = context["ti"].xcom_pull(task_ids="fetch_elering_price")
    records = [r for r in data.get("ee", []) if r.get("price") is not None]

    pg = PostgresHook(postgres_conn_id=CONNECTION_ID)
    conn = pg.get_conn()
    try:
        with conn, conn.cursor() as cur:
            for r in records:
                cur.execute(
                    """
                    INSERT INTO electricity_price_data (timestamp, date_and_time, nps_estonia)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (timestamp) DO UPDATE SET nps_estonia = EXCLUDED.nps_estonia
                    """,
                    (r["timestamp"], _utc(r["timestamp"]), r["price"]),
                )
    finally:
        conn.close()

    print(f"Stored {len(records)} price rows.")


# bronze column -> (section, Elering field)
SYSTEM_FIELD_MAP = {
    "production": ("real", "production"),
    "consumption": ("real", "consumption"),
    "wind_prod": ("real", "production_renewable"),
    "solar_prod": ("real", "solar_energy_production"),
    "frequency": ("real", "frequency"),
    "balance": ("real", "system_balance"),
    "ac_balance": ("real", "ac_balance"),
    "planned_prod": ("plan", "production"),
    "planned_cons": ("plan", "consumption"),
    "planned_losses": ("plan", "losses"),
    "planned_balance": ("plan", "system_balance"),
    "planned_ac_balance": ("plan", "ac_balance"),
    "wind_prod_forecast": ("plan", "production_renewable"),
    "wind_prod_forecast2": ("plan", "production_renewable_operator"),
    "solar_prod_forecast": ("plan", "solar_energy_forecast"),
    "solar_prod_forecast2": ("plan", "solar_energy_forecast_operator"),
}
# NOT NULL in electricity_system_data: rows are stored once all of these are published.
# Until then the 48 h overlap requests them again on the next runs.
SYSTEM_REQUIRED = ["production", "consumption", "wind_prod", "solar_prod"]


def store_elering_system(**context):
    data = context["ti"].xcom_pull(task_ids="fetch_elering_system")

    # merge "real" and "plan" records on timestamp
    by_ts = {}
    for section in ("real", "plan"):
        for record in data.get(section, []):
            by_ts.setdefault(record["timestamp"], {})[section] = record

    columns = list(SYSTEM_FIELD_MAP)
    rows = []
    not_published = 0
    for ts, sections in sorted(by_ts.items()):
        values = {col: sections.get(sec, {}).get(field) for col, (sec, field) in SYSTEM_FIELD_MAP.items()}
        if any(values[col] is None for col in SYSTEM_REQUIRED):
            not_published += 1
            continue
        rows.append((ts, _utc(ts), *[values[col] for col in columns]))

    placeholders = ", ".join(["%s"] * (len(columns) + 2))
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns)
    insert_sql = f"""
        INSERT INTO electricity_system_data (timestamp, date_and_time, {", ".join(columns)})
        VALUES ({placeholders})
        ON CONFLICT (timestamp) DO UPDATE SET {updates}
    """

    pg = PostgresHook(postgres_conn_id=CONNECTION_ID)
    conn = pg.get_conn()
    try:
        with conn, conn.cursor() as cur:
            for row in rows:
                cur.execute(insert_sql, row)
    finally:
        conn.close()

    print(f"Stored {len(rows)} system rows, {not_published} not fully published yet.")

# ---------- Estonian Weather Service ----------
def fetch_weather_data():
    response = requests.get(EST_WEATHER_API, timeout=10)
    response.raise_for_status()
    data = response.text
    return data



def store_weather_data(**context):
    ti = context['ti']
    data = ti.xcom_pull(task_ids='fetch_weather_data')

    pg = PostgresHook(postgres_conn_id=CONNECTION_ID)
    root = ET.fromstring(data)
    timestamp = int(root.attrib['timestamp'])
    observation_id = pg.get_first(
        """
        INSERT INTO observations (timestamp)
        VALUES (%s)
        ON CONFLICT (timestamp)
        DO UPDATE SET timestamp = EXCLUDED.timestamp
        RETURNING id
        """,
        parameters=(timestamp,)
    )[0]


    stations = root.findall('station')
    for station in stations:
        name = station.findtext('name')
        name = name if name else None

        wmocode = station.findtext('wmocode')
        wmocode = int(wmocode) if wmocode else None

        longitude = station.findtext('longitude')
        longitude = float(longitude) if longitude else None

        latitude = station.findtext('latitude')
        latitude = float(latitude) if latitude else None

        phenomenon = station.findtext('phenomenon') 
        phenomenon = phenomenon if phenomenon else None

        visibility = station.findtext('visibility')
        visibility = float(visibility) if visibility else None

        precipitations = station.findtext('precipitations')
        precipitations = float(precipitations) if precipitations else None

        airpressure = station.findtext('airpressure')
        airpressure = float(airpressure) if airpressure else None

        relativehumidity = station.findtext('relativehumidity')
        relativehumidity = float(relativehumidity) if relativehumidity else None

        airtemperature = station.findtext('airtemperature')
        airtemperature = float(airtemperature) if airtemperature else None

        winddirection = station.findtext('winddirection')
        winddirection = float(winddirection) if winddirection else None

        windspeed = station.findtext('windspeed')
        windspeed = float(windspeed) if windspeed else None

        windspeedmax = station.findtext('windspeedmax')
        windspeedmax = float(windspeedmax) if windspeedmax else None

        waterlevel = station.findtext('waterlevel')
        waterlevel = float(waterlevel) if waterlevel else None

        waterlevel_eh2000 = station.findtext('waterlevel_eh2000')
        waterlevel_eh2000 = float(waterlevel_eh2000) if waterlevel_eh2000 else None

        watertemperature = station.findtext('watertemperature')
        watertemperature = float(watertemperature) if watertemperature else None

        uvindex = station.findtext('uvindex')
        uvindex = float(uvindex) if uvindex else None

        sunshineduration = station.findtext('sunshineduration')
        sunshineduration = float(sunshineduration) if sunshineduration else None

        globalradiation = station.findtext('globalradiation')
        globalradiation = float(globalradiation) if globalradiation else None


        station_id = pg.get_first(
            """
            INSERT INTO stations (name, wmocode, longitude, latitude)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (name)
            DO UPDATE SET
                wmocode = EXCLUDED.wmocode,
                longitude = EXCLUDED.longitude,
                latitude = EXCLUDED.latitude
            RETURNING id
            """,
            parameters=(name, wmocode, longitude, latitude)
        )[0]
        pg.run(
            "INSERT INTO station_observations (observation_id, station_id, phenomenon, visibility, precipitations, airpressure, relativehumidity, airtemperature, winddirection, windspeed, windspeedmax, waterlevel, waterlevel_eh2000, watertemperature, uvindex, sunshineduration, globalradiation)" \
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (observation_id, station_id) DO NOTHING",
            parameters=(observation_id, station_id, phenomenon, visibility, precipitations, airpressure, relativehumidity, 
                        airtemperature, winddirection, windspeed, windspeedmax, waterlevel, 
                        waterlevel_eh2000, watertemperature, uvindex, sunshineduration, 
                        globalradiation)
        )
    print("Weather data stored successfully.")

# ---------- data quality checks on bronze ----------

def _run_checks(name, sql, parameters=None):
    """Run a query that returns one row of booleans; fail the task if any of them is not true."""
    pg = PostgresHook(postgres_conn_id=CONNECTION_ID)
    conn = pg.get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, parameters)
            values = cur.fetchone()
            checks = [col.name for col in cur.description]
    finally:
        conn.close()

    for check, ok in zip(checks, values):
        print(f"{name}.{check}: {'OK' if ok is True else 'FAILED'}")
    failed = [check for check, ok in zip(checks, values) if ok is not True]
    if failed:
        raise ValueError(f"Data quality checks failed for {name}: {', '.join(failed)}")


def check_elering_price(**context):
    # day-ahead prices are known in advance, so the run's own interval must have prices
    _run_checks(
        "elering_price",
        """
        SELECT
            COUNT(*) > 0                                                       AS has_rows,
            COUNT(*) FILTER (WHERE nps_estonia NOT BETWEEN -500 AND 4000) = 0  AS price_in_range
        FROM electricity_price_data
        WHERE date_and_time >= %s AND date_and_time < %s
        """,
        (_naive_utc(context["data_interval_start"]), _naive_utc(context["data_interval_end"])),
    )


def check_elering_system(**context):
    # actual values arrive late, so the whole 48 h request window is checked
    _run_checks(
        "elering_system",
        """
        SELECT
            COUNT(*) > 0                                                    AS has_rows,
            COUNT(*) FILTER (WHERE consumption < 0 OR production < 0) = 0   AS non_negative,
            COUNT(*) FILTER (WHERE date_and_time > (now() AT TIME ZONE 'UTC') + INTERVAL '1 hour') = 0
                                                                            AS no_future_rows
        FROM electricity_system_data
        WHERE date_and_time >= %s AND date_and_time < %s
        """,
        (
            _naive_utc(context["data_interval_start"] - ELERING_OVERLAP),
            _naive_utc(context["data_interval_end"]),
        ),
    )


def check_weather(**context):
    # weather is loaded by load_raw_data (pipeline.py); check its latest snapshot
    _run_checks(
        "weather",
        """
        WITH latest AS (
            SELECT id, to_timestamp(timestamp) AS observed_at
            FROM observations
            ORDER BY timestamp DESC
            LIMIT 1
        ),
        rows AS (
            SELECT so.*
            FROM station_observations so
            JOIN latest l ON l.id = so.observation_id
        )
        SELECT
            (SELECT observed_at FROM latest) >= now() - INTERVAL '2 hours'               AS is_recent,
            (SELECT COUNT(*) FROM rows) >= 50                                            AS enough_stations,
            (SELECT COUNT(*) FROM rows WHERE airtemperature NOT BETWEEN -60 AND 60) = 0  AS temperature_plausible,
            (SELECT COUNT(*) FROM rows WHERE windspeed < 0) = 0                          AS wind_non_negative
        """,
    )


# ---------- DAG ----------

with DAG(
    dag_id="elering_dbt_pipeline",
    description="Load Elering data and Estonian Weather Service into bronze, check bronze and build silver and gold with dbt",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    schedule="15 * * * *",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["api", "bronze", "dbt", "silver", "gold"],
) as dag:

    # ---------- bronze: Elering ----------
    t_fetch_price = PythonOperator(
        task_id="fetch_elering_price",
        python_callable=fetch_elering,
        op_kwargs={"endpoint": ELERING_PRICE_ENDPOINT},
        retries=3,
    )
    t_store_price = PythonOperator(
        task_id="store_elering_price",
        python_callable=store_elering_price,
    )

    t_fetch_system = PythonOperator(
        task_id="fetch_elering_system",
        python_callable=fetch_elering,
        op_kwargs={"endpoint": ELERING_SYSTEM_ENDPOINT},
        retries=3,
    )
    t_store_system = PythonOperator(
        task_id="store_elering_system",
        python_callable=store_elering_system,
    )
    t_fetch_weather= PythonOperator(
        task_id="fetch_weather_data",
        python_callable=fetch_weather_data,
        retries=3,
    )
    t_store_weather = PythonOperator(
        task_id="store_weather_data",
        python_callable=store_weather_data,
    )

    # ---------- bronze: data quality checks (fail fast) ----------
    t_check_price = PythonOperator(
        task_id="check_elering_price",
        python_callable=check_elering_price,
        retries=0,
    )
    t_check_system = PythonOperator(
        task_id="check_elering_system",
        python_callable=check_elering_system,
        retries=0,
    )
    t_check_weather = PythonOperator(
        task_id="check_weather",
        python_callable=check_weather,
        retries=0,
    )

    # ---------- silver and gold: dbt ----------
    dbt_deps = BashOperator(
        task_id="dbt_deps",
        # install packages only if missing, so hourly runs do not depend on the dbt hub
        bash_command=f"[ -d {DBT_DIR}/dbt_packages/dbt_utils ] || dbt deps {DBT_FLAGS}",
    )

    test_bronze = BashOperator(
        task_id="test_bronze",
        bash_command=f"dbt test --select source:bronze {DBT_FLAGS}",
    )

    run_silver = BashOperator(
        task_id="run_silver",
        bash_command=f"dbt run --selector silver_models {DBT_FLAGS}",
    )

    test_silver = BashOperator(
        task_id="test_silver",
        bash_command=f"dbt test --selector silver_models {DBT_FLAGS}",
    )

    run_gold = BashOperator(
        task_id="run_gold",
        bash_command=f"dbt run --selector gold_models {DBT_FLAGS}",
    )

    test_gold = BashOperator(
        task_id="test_gold",
        bash_command=f"dbt test --selector gold_models {DBT_FLAGS}",
    )

    t_fetch_price >> t_store_price >> t_check_price
    t_fetch_system >> t_store_system >> t_check_system
    t_fetch_weather >> t_store_weather >> t_check_weather
    [t_check_price, t_check_system, t_check_weather] >> dbt_deps
    dbt_deps >> test_bronze >> run_silver >> test_silver >> run_gold >> test_gold

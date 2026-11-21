#!/usr/bin/env bash
# Compiles the dbt analyses (the 5 Project 1 business questions) and runs them
# against the gold layer. Output is written to results/<query>.md.
#
# Usage (from the P2 directory, with the stack running):
#   bash scripts/run_analyses.sh
set -euo pipefail

# Git Bash on Windows would rewrite container paths like /dbt into Windows paths.
export MSYS_NO_PATHCONV=1

cd "$(dirname "$0")/.."

DBT_FLAGS="--no-use-colors --project-dir /dbt --profiles-dir /dbt"
COMPILED_DIR="dbt_project/target/compiled/energy_weather/analyses"
RESULTS_DIR="results"

docker compose exec -T airflow-scheduler dbt compile --select "path:analyses" $DBT_FLAGS > /dev/null
mkdir -p "$RESULTS_DIR"

for sql_file in "$COMPILED_DIR"/*.sql; do
    name="$(basename "$sql_file" .sql)"
    out="$RESULTS_DIR/$name.md"
    {
        echo "# $name"
        echo
        echo "Generated $(date -u '+%Y-%m-%d %H:%M UTC') from \`dbt_project/analyses/$name.sql\`."
        echo
        echo '```'
        docker compose exec -T project-db \
            psql -U "${POSTGRES_USER:-project_user}" -d "${POSTGRES_DB:-project_db}" -P pager=off < "$sql_file"
        echo '```'
    } > "$out"
    echo "wrote $out"
done

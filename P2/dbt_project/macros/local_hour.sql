{#
  Convert a Unix timestamp (seconds, UTC) to the start of the local Estonian hour
  (timestamp without time zone). Business questions are about local hours of the day.
  Note: on the autumn DST change two UTC hours fall into the same local hour;
  staging models aggregate them into one row so the hourly grain stays unique.
#}
{% macro local_hour(unix_ts_column) -%}
    date_trunc('hour', to_timestamp({{ unix_ts_column }}) at time zone 'Europe/Tallinn')
{%- endmacro %}

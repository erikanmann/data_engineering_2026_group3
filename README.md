# data_engineering_2026_group3
github repo for Data Engineering (LTAT.02.007) group project


## Setup

First, move to correct folder

```bash
cd P2
```

Then copy environment defaults (no edits needed)

```bash
cp .env_example .env
```

After that build the dbt and Airflow image

```bash
docker compose build
```

To start all services in the background run:

```bash
docker compose up -d 
```

When this is complited then check with following command that everything is healty and running:

```bash
docker compose ps
```

## Services

| Service       | URL / connection                    | Credentials                 |
|---------------|-------------------------------------|-----------------------------|
| dbt           | `docker compose exec dbt dbt <cmd>` | —                           |
| Airflow UI    | http://localhost:8080                | airflow / airflow           |
| pgAdmin       | http://localhost:5051                | admin@example.com / admin   |
| project-db     | host `localhost`, port `5434`       | project_user / project_pass   |
| airflow-db    | host `localhost`, port `5435`       | airflow / airflow  

## Connect pgAdmin to project-db
In pgAdmin → Object → Register → Server:

- **General tab → Name**: `project-db`
- **Connection tab**:
  - **Host name / address**: `project-db`
  - **Port**: `5432`
  - **Maintenance database**: `project_db`
  - **Username**: `project_user` 
  - **Password**: `project_pass`

If you changed the default credentials in `.env` file, use those instead.

## Airflow dependencies graph

![alt text](image-1.png)

## Dbt dependencies lineage graph

![alt text](image.png)

## Analyses 

To run ananlyses, open git bash and run:

```bash
cd P2/
bash scripts/run_analyses.sh
```
### Results

### 1. Most expensive hours per season

 season | hour | avg_price 
--------|------|-----------
 Autumn |   17 |    120.92
 Autumn |   15 |    120.53
 Autumn |   16 |    118.43
 Winter |   17 |    229.45
 Winter |   20 |    203.90
 Winter |    9 |    202.14

This table shows the top three most expensive hours per season based on average price. Hour 17 is the most expensive hour in both Autumn and Winter, with average prices of 120.92 and 229.45 respectively.

Link to the SQL query: [q1_most_expensive_hours_per_season.sql](./P2/dbt_project/analyses/q1_most_expensive_hours_per_season.sql)

 ### 2. Temperature vs Consumption

  temperature_range | avg_consumption | hours 
-------------------|-----------------|-------
 [0, 10)           |          1162.2 |    14

 This table shows the average consumption for different temperature ranges. Temperature between 0 and 10 has an average consumption of 1162.2 over 14 hours. The reason for this table having only one row is that during the time of analysis, average temperature was only in the range of 0 to 10 degrees.

 Link to the SQL query: [q2_temperature_vs_consumption.sql](./P2/dbt_project/analyses/q2_temperature_vs_consumption.sql)

 ### 3. Wind category vs Price

  wind_category | avg_price | hours 
---------------|-----------|-------
 High wind     |    177.20 |     8
 Calm wind     |    199.94 |     8
 Medium wind   |    210.81 |    15

 Shows the average price for different wind categories. High wind has the lowest average price of 177.20 over 8 hours, while medium wind has the highest average price of 210.81 over 15 hours.

 Link to the SQL query: [q3_price_high_wind_vs_calm.sql](./P2/dbt_project/analyses/q3_price_high_wind_vs_calm.sql)

### 4. Weather conditions during near-zero prices

 date_full | hour | price | avg_air_temperature | avg_wind_speed | max_wind_speed | avg_precipitations | wind_production | solar_production | renewable_share | production | consumption 
-----------|------|-------|---------------------|----------------|----------------|--------------------|-----------------|------------------|-----------------|------------|-------------
NULL|NULL|NULL|NULL|NULL|NULL|NULL|NULL|NULL|NULL|NULL|NULL

Shows the weather conditions during hours with near-zero prices. The reason for this table being empty is that there were no hours with near-zero prices during the analysis period.

Link to the SQL query: [q4_near_zero_price_weather.sql](./P2/dbt_project/analyses/q4_near_zero_price_weather.sql)

### 5. Correlation with near-zero prices

 feature | correlation 
-------------------|-------------
 air_temperature   |NULL            
 wind_speed        |NULL            
 wind_speed_max    |NULL            
 precipitations    |NULL            
 sunshine_duration |NULL            
 wind_production   |NULL            
 solar_production  |NULL            
 renewable_share   |NULL            
 production        |NULL            
 consumption       |NULL            

Shows the correlation between weather features and near-zero prices. The reason for this table being empty is that there were no hours with near-zero prices during the analysis period.

Link to the SQL query: [q5_near_zero_price_correlations.sql](./P2/dbt_project/analyses/q5_near_zero_price_correlations.sql)
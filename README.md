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

## Sercvices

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

![alt text](image-2.png)

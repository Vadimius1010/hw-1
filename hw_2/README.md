# ДЗ2. Airflow, слои STG/ODS и SCD2

Пайплайн продолжает [ДЗ1](https://github.com/Vadimius1010/hw-1): тот же каталог персонажей Rick and Morty API. ДЗ1 один раз кладёт плоскую таблицу. Здесь загрузка разложена на задачи Airflow, сырой и очищенный слои, инкремент и историю изменений.

Живой API не отдаёт управляемые пакеты и повтор одного и того же изменения. Поэтому вход зафиксирован в `sample_data/`: это снимок API от 6 декабря 2026, 826 персонажей. Скрипт съёма — [`scripts/build_samples.py`](scripts/build_samples.py).

## Слои

```mermaid
flowchart LR
  batchFiles["sample_data batches"] --> extract["extract_to_stg"]
  extract --> stg["stg.characters_raw"]
  stg --> dbtRun["dbt_run_ods"]
  dbtRun --> ods["ods.characters"]
  ods --> snapshot["dbt_snapshot"]
  snapshot --> scd["dds.characters_scd"]
  ods --> tests["dbt_test"]
```

### STG, `stg.characters_raw`

Сырой JSON персонажа, как в файле пакета. Гранулярность — одна запись персонажа в пакете. Ключ `(batch_id, character_id)`. Повтор пакета не добавляет строку: `ON CONFLICT DO NOTHING`. Пакеты накапливаются, слой не перезаписывается.

| Поле | Тип |
| :--- | :--- |
| `batch_id` | `TEXT` |
| `character_id` | `INTEGER` |
| `payload` | `JSONB` |
| `loaded_at` | `TIMESTAMPTZ` |

### ODS, `ods.characters`

Актуальный типизированный персонаж. Гранулярность — один `id`. Модель dbt `characters` материализуется как `incremental` со стратегией `merge`. В инкрементальном режиме в merge попадает только текущий `batch_id`: новый ключ вставляется, изменившийся `row_hash` обновляет строку, персонажи вне пакета не трогаются.

| Поле | Тип |
| :--- | :--- |
| `id` | integer, ключ merge |
| `name`, `status`, `species`, `gender`, `origin_name`, `location_name` | text |
| `type` | text, пустая строка API становится `NULL` |
| `episode_count` | integer |
| `created` | timestamptz |
| `batch_id` | text, пакет последнего изменения |
| `row_hash` | text, хеш бизнес-атрибутов без `batch_id` |

### DDS, `dds.characters_scd`

SCD2 той же сущности через dbt snapshot `characters_scd`, `strategy='check'` по `row_hash`. Бизнес-ключ `id`. Интервалы `dbt_valid_from` / `dbt_valid_to` задаёт время запуска snapshot: API не сообщает момент смены атрибута, поле `created` — это появление записи в каталоге. У каждого `id` не больше одной актуальной версии (`dbt_valid_to IS NULL`), интервалы не пересекаются.

Удаления версии не закрывают. Пакеты — срезы каталога, а не полная замена: отсутствие id во втором пакете не значит, что персонаж удалён. `invalidate_hard_deletes` выключен.

Изменения, которые открывают новую версию, записаны в [`sample_data/changes.json`](sample_data/changes.json):

| id | имя | было | стало |
| :--- | :--- | :--- | :--- |
| 1 | Rick Sanchez | Alive, Citadel of Ricks | Dead, Earth (Homework Dimension) |
| 8 | Adjudicator Rick | Dead, Citadel of Ricks | Alive, Earth (Homework Dimension) |

Инкремент сделан в ODS и SCD2. STG только дописывает пакеты. Прогресс успешного пакета пишется в `etl.batch_progress`.

## Пакеты

| `batch_id` | Содержимое | Строк в файле |
| :--- | :--- | ---: |
| `batch_001` | id 1–400, атрибуты API | 400 |
| `batch_002` | id 401–826 и изменённые копии id 1 и 8 | 428 |

## Как запустить

Нужны Docker и Docker Compose. Команды из каталога `hw_2`.

```bash
cd hw_2
cp .env.example .env
docker compose up -d
docker compose ps
```

Дождитесь `healthy` у `hw2_airflow_scheduler`. Хранилище Postgres 15 слушает `127.0.0.1:25432`. UI Airflow: http://127.0.0.1:28080, пользователь `admin`, пароль из `.env` (`admin_local_only` в примере).

Три запуска с пустого тома. `batch_id` передаётся в conf и попадает в параметр DAG.

```bash
docker compose exec airflow-scheduler airflow dags trigger characters_etl \
  --run-id hw2_batch_001 --conf '{"batch_id": "batch_001"}'

docker compose exec airflow-scheduler airflow dags trigger characters_etl \
  --run-id hw2_batch_002 --conf '{"batch_id": "batch_002"}'

docker compose exec airflow-scheduler airflow dags trigger characters_etl \
  --run-id hw2_batch_002_replay --conf '{"batch_id": "batch_002"}'
```

DAG `characters_etl` ждёт завершения предыдущего запуска (`max_active_runs=1`). Задачи идут по цепочке: `extract_to_stg`, `dbt_run_ods`, `dbt_snapshot_characters`, `dbt_test`, `mark_batch_loaded`. У задач две повторные попытки с паузой 30 секунд.

Чтение слоёв:

```bash
docker compose exec -T postgres psql -U hw2_user -d hw2 < sql/layer_counts.sql
```

Отдельно:

```sql
SELECT COUNT(*) FROM stg.characters_raw;
SELECT COUNT(*) FROM ods.characters;
SELECT COUNT(*), COUNT(*) FILTER (WHERE dbt_valid_to IS NULL) FROM dds.characters_scd;
```

## Повторная обработка

Прогон 6 декабря 2026 с пустого тома. Результаты запросов лежат в `evidence/`.

| Запуск | STG строк | ODS | SCD2 все версии | SCD2 актуальные |
| :--- | ---: | ---: | ---: | ---: |
| `hw2_batch_001` | 400 | 400 | 400 | 400 |
| `hw2_batch_002` | 828 | 826 | 828 | 826 |
| повтор `batch_002` | 828 | 826 | 828 | 826 |

После второго пакета у id 1 и 8 две версии: прежняя закрыта, новая актуальна. Повтор не добавил строк STG (`вставлено 0`), не увеличил ODS и не открыл лишних версий SCD2. Несколько актуальных версий одного id: 0. Пересечений интервалов: 0.

Логи: `evidence/batch_001_extract.log`, `evidence/batch_002_extract.log`, `evidence/batch_002_replay_extract.log`, `evidence/batch_002_dbt_test.log`, `evidence/batch_002_snapshot.log`, `evidence/batch_002_replay_snapshot.log`.

## Проверки качества

На каждом успешном запуске `dbt test --select ods.characters` проверяет:

- `unique` и `not_null` по `ods.characters.id`;
- `not_null` по `name` и `status`.

В `evidence/batch_002_dbt_test.log` все четыре теста `PASS`. Если тест падает, задача `dbt_test` становится `failed`.

Нарушение вынесено в отдельный DAG `characters_dq_failure`, чтобы не ломать основной граф. Он пишет в `dq.bad_rows` две строки с `id = 1` и запускает тот же unique-тест на модели `characters_bad`.

```bash
docker compose exec airflow-scheduler airflow dags trigger characters_dq_failure \
  --run-id hw2_dq_failure
```

`seed_duplicate` завершается успешно, `dbt_test_unique` падает: `FAIL unique_characters_bad_id`. Лог — `evidence/dq_failure_dbt_test.log`.

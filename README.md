# ДЗ-1. ETL: Rick and Morty API → Postgres

Продолжение этого пайплайна — в [hw_2](hw_2/README.md): Airflow, слои STG/ODS, инкрементальная загрузка, dbt и SCD2.
Аналитическая витрина и дашборд Superset — в [hw_3](hw_3/README.md).

Разовый пайплайн: Jupyter Notebook забирает персонажей из публичного REST API и записывает их в Postgres.

## Источник

- Название: Rick and Morty API, ресурс Character.
- Тип: REST API.
- Endpoint: `GET https://rickandmortyapi.com/api/character?page={n}`.
- Документация: https://rickandmortyapi.com/documentation/#character

Ключ не нужен. Страница ответа содержит объект `info` и массив `results` (до 20 персонажей). Следующая страница лежит в `info.next`.

Объём на момент съёма: 826 персонажей, 42 страницы (`info.count = 826`, `info.pages = 42`).

Этот API выбран потому, что у него явная пагинация и открытый доступ без ключа. Extract делает серию запросов, а не читает один локальный файл.

Фрагмент ответа первой страницы:

```json
{
  "info": {
    "count": 826,
    "pages": 42,
    "next": "https://rickandmortyapi.com/api/character?page=2",
    "prev": null
  },
  "results": [
    {
      "id": 1,
      "name": "Rick Sanchez",
      "status": "Alive",
      "species": "Human",
      "type": "",
      "gender": "Male",
      "origin": {"name": "Earth (C-137)", "url": "https://rickandmortyapi.com/api/location/1"},
      "location": {"name": "Citadel of Ricks", "url": "https://rickandmortyapi.com/api/location/3"},
      "image": "https://rickandmortyapi.com/api/character/avatar/1.jpeg",
      "episode": ["https://rickandmortyapi.com/api/episode/1"],
      "url": "https://rickandmortyapi.com/api/character/1",
      "created": "2017-11-04T18:48:46.250Z"
    }
  ]
}
```

В живом ответе у Рика 51 URL в `episode`; в примере оставлен один элемент.

## Схема данных источника

Один элемент `results`:

| Поле | Тип в JSON | Пример |
| :--- | :--- | :--- |
| `id` | number | `1` |
| `name` | string | `Rick Sanchez` |
| `status` | string | `Alive` |
| `species` | string | `Human` |
| `type` | string | `""` |
| `gender` | string | `Male` |
| `origin` | object `{name, url}` | `Earth (C-137)` |
| `location` | object `{name, url}` | `Citadel of Ricks` |
| `image` | string | URL аватарки |
| `episode` | array of string | URL эпизодов |
| `url` | string | URL персонажа |
| `created` | string, ISO-8601 | `2017-11-04T18:48:46.250Z` |

Пример строки источника: Rick Sanchez, `id = 1`, `Alive`, `Human`, пустой `type`, `Male`, origin `Earth (C-137)`, location `Citadel of Ricks`, 51 эпизод, `created = 2017-11-04T18:48:46.250Z`.

`image`, `url`, список URL эпизодов и URL внутри `origin` / `location` в таблицу не пишутся.

## Схема целевой таблицы

Postgres, схема `stg`, таблица `stg.characters`. Её создаёт [`init/init.sql`](init/init.sql).

| Поле | Тип | Ограничение |
| :--- | :--- | :--- |
| `id` | `INTEGER` | первичный ключ |
| `name` | `TEXT` | `NOT NULL` |
| `status` | `TEXT` | `NOT NULL` |
| `species` | `TEXT` | `NOT NULL` |
| `type` | `TEXT` | пустая строка API становится `NULL` |
| `gender` | `TEXT` | `NOT NULL` |
| `origin_name` | `TEXT` | `NOT NULL`, из `origin.name` |
| `location_name` | `TEXT` | `NOT NULL`, из `location.name` |
| `episode_count` | `INTEGER` | `NOT NULL`, длина массива `episode` |
| `created` | `TIMESTAMPTZ` | `NOT NULL` |
| `loaded_at` | `TIMESTAMPTZ` | `DEFAULT now()`, проставляет сама БД |

Пример строки в таблице: `(1, 'Rick Sanchez', 'Alive', 'Human', NULL, 'Male', 'Earth (C-137)', 'Citadel of Ricks', 51, '2017-11-04 18:48:46.250+00', <loaded_at>)`.

Повторный запуск не создаёт дубли: вставка идёт с `ON CONFLICT (id) DO NOTHING`.

## Архитектура

Источник → ноутбук → целевая БД.

```mermaid
flowchart LR
  api["RickAndMortyAPI"] --> extract["Extract_pagination"]
  extract --> transform["Transform_flatten"]
  transform --> load["Load_ON_CONFLICT"]
  load --> pg["Postgres_stg.characters"]
```

1. Extract читает страницы, пока `info.next` не пустой. На 429 и 5xx запрос повторяется.
2. Transform разворачивает `origin` и `location`, считает `episode_count`, пустой `type` заменяет на `NULL`, `created` приводит к `timestamptz`.
3. Load пишет строки в `stg.characters`.

## Как запустить

Команды выполняются из каталога `hw-1`. Нужны Docker, Docker Compose и Python 3.11.

```bash
git clone https://github.com/Vadimius1010/hw-1.git
cd hw-1

cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

docker compose up -d
docker compose ps
```

Дождитесь статуса `healthy` у `hw1_postgres`. Сервис слушает `localhost:5433`, чтобы не пересечься с Postgres на порту 5432. Схему и таблицу создаёт `init/init.sql` при первом старте тома.

Дальше выполните ноутбук сверху вниз:

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/etl.ipynb
```

Тот же файл можно открыть через `jupyter notebook notebooks/etl.ipynb` и запустить все ячейки.

Проверка в БД:

```bash
docker compose exec postgres psql -U hw1_user -d hw1 -c "SELECT COUNT(*) FROM stg.characters;"
docker compose exec postgres psql -U hw1_user -d hw1 -c "SELECT id, name, status, species, type, gender, origin_name, location_name, episode_count, created FROM stg.characters ORDER BY id LIMIT 5;"
```

Ожидаемый `COUNT(*)` - 826, если API не изменил каталог. Пользователь и имя базы берутся из `.env.example`.

## Результат последней ячейки

Повторный прогон `notebooks/etl.ipynb`. Новых строк не добавилось, в таблице остались ранее загруженные персонажи.

```text
COUNT(*) = 826

   id          name status species  type  gender                     origin_name                  location_name  episode_count                       created
0   1  Rick Sanchez  Alive   Human  None    Male                   Earth (C-137)               Citadel of Ricks             51 2017-11-04 18:48:46.250+00:00
1   2   Morty Smith  Alive   Human  None    Male                         unknown               Citadel of Ricks             51 2017-11-04 18:50:21.651+00:00
2   3  Summer Smith  Alive   Human  None  Female  Earth (Replacement Dimension)  Earth (Replacement Dimension)             42 2017-11-04 19:09:56.428+00:00
3   4    Beth Smith  Alive   Human  None  Female  Earth (Replacement Dimension)  Earth (Replacement Dimension)             42 2017-11-04 19:22:43.665+00:00
4   5   Jerry Smith  Alive   Human  None    Male  Earth (Replacement Dimension)  Earth (Replacement Dimension)             39 2017-11-04 19:26:56.301+00:00
```

`None` в колонке `type` - это `NULL` в Postgres.

## Что можно улучшить

- Обновлять изменившиеся атрибуты через `ON CONFLICT DO UPDATE`. Сейчас повторный запуск оставляет уже записанную строку как есть.
- Хранить эпизоды отдельной таблицей. Сейчас от массива `episode` остаётся только число.
- Кэшировать ответы API. Повторный прогон снова обходит все 42 страницы и может упереться в ответ 429.
- Перенести ноутбук в DAG, когда загрузку нужно запускать по расписанию.

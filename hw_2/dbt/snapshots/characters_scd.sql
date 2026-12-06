{% snapshot characters_scd %}
{{ config(
    target_schema='dds',
    unique_key='id',
    strategy='check',
    check_cols=['row_hash'],
    invalidate_hard_deletes=false
) }}

-- История персонажа. Границы dbt_valid_from/dbt_valid_to — время запуска snapshot:
-- API не сообщает момент изменения атрибута, created относится к появлению записи.
-- Пакеты являются срезами каталога, поэтому отсутствие id в пакете не закрывает версию.
select
    id,
    name,
    status,
    species,
    type,
    gender,
    origin_name,
    location_name,
    episode_count,
    created,
    row_hash
from {{ ref('characters') }}
{% endsnapshot %}

{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='id'
) }}

with raw as (
    select
        character_id,
        payload,
        batch_id
    from {{ source('stg', 'characters_raw') }}
    {% if is_incremental() %}
    where batch_id = '{{ var("batch_id") }}'
    {% endif %}
),

typed as (
    select
        character_id as id,
        payload->>'name' as name,
        payload->>'status' as status,
        payload->>'species' as species,
        nullif(payload->>'type', '') as type,
        payload->>'gender' as gender,
        payload->'origin'->>'name' as origin_name,
        payload->'location'->>'name' as location_name,
        coalesce(jsonb_array_length(payload->'episode'), 0) as episode_count,
        (payload->>'created')::timestamptz as created,
        batch_id,
        md5(concat_ws(
            '||',
            payload->>'name',
            payload->>'status',
            payload->>'species',
            coalesce(payload->>'type', ''),
            payload->>'gender',
            payload->'origin'->>'name',
            payload->'location'->>'name',
            coalesce(jsonb_array_length(payload->'episode'), 0)::text,
            payload->>'created'
        )) as row_hash
    from raw
)

select * from typed

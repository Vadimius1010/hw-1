{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='id'
) }}

with raw as (
    select
        distinct on (r.character_id) r.character_id,
        r.payload,
        r.batch_id
    from {{ source('stg', 'characters_raw') }} r
    {% if is_incremental() %}
    left join {{ this }} current on current.id = r.character_id
    where r.batch_id = '{{ var("batch_id") | replace("'", "''") }}'
      and (current.id is null or r.batch_id > current.batch_id)
    {% endif %}
    -- Fixed-width batch IDs encode source order, not arrival time.
    order by r.character_id, r.batch_id desc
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

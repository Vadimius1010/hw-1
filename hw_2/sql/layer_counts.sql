SELECT 'stg' AS layer, COUNT(*) AS rows, COUNT(DISTINCT character_id) AS ids
FROM stg.characters_raw
UNION ALL
SELECT 'ods', COUNT(*), COUNT(DISTINCT id) FROM ods.characters
UNION ALL
SELECT 'scd_all', COUNT(*), COUNT(DISTINCT id) FROM dds.characters_scd
UNION ALL
SELECT 'scd_current', COUNT(*), COUNT(DISTINCT id)
FROM dds.characters_scd
WHERE dbt_valid_to IS NULL;

SELECT COUNT(*) AS ids_with_several_current
FROM (
    SELECT id
    FROM dds.characters_scd
    WHERE dbt_valid_to IS NULL
    GROUP BY id
    HAVING COUNT(*) > 1
) current_versions;

SELECT COUNT(*) AS overlapping_intervals
FROM dds.characters_scd AS left_version
JOIN dds.characters_scd AS right_version
    ON left_version.id = right_version.id
    AND left_version.dbt_scd_id <> right_version.dbt_scd_id
    AND left_version.dbt_valid_from < COALESCE(right_version.dbt_valid_to, 'infinity')
    AND right_version.dbt_valid_from < COALESCE(left_version.dbt_valid_to, 'infinity');

SELECT id, status, location_name, dbt_valid_from, dbt_valid_to
FROM dds.characters_scd
WHERE id IN (1, 8)
ORDER BY id, dbt_valid_from;

\set ON_ERROR_STOP on
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM dm.characters_by_location_status
        GROUP BY location_name, status
        HAVING location_name IS NULL OR status IS NULL OR count(*) <> 1
    ) THEN
        RAISE EXCEPTION 'Invalid mart key';
    END IF;
    IF EXISTS (
        WITH expected AS (
            SELECT COALESCE(NULLIF(trim(location_name), ''), 'unknown') AS location_name,
                   COALESCE(NULLIF(trim(status), ''), 'unknown') AS status,
                   count(DISTINCT id) AS character_count, sum(episode_count) AS episode_count_sum
            FROM ods.characters GROUP BY 1, 2
        ), actual AS (
            SELECT * FROM dm.characters_by_location_status
        )
        (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
        UNION ALL
        (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
    ) THEN
        RAISE EXCEPTION 'Mart differs from independent ODS aggregation';
    END IF;
END $$;
\echo PASS: mart key and group metrics match ODS
SELECT count(*) AS groups, sum(character_count) AS characters, sum(episode_count_sum) AS appearances
FROM dm.characters_by_location_status;
SELECT * FROM dm.characters_by_location_status
WHERE location_name IN ('Abadango', 'Citadel of Ricks', 'Earth (Homework Dimension)')
ORDER BY location_name, status;
COMMIT;

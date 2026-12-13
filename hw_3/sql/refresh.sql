\set ON_ERROR_STOP on
-- Serialize refreshes before taking the snapshot used to read ODS.
SELECT pg_advisory_lock(31003, 1);
BEGIN ISOLATION LEVEL REPEATABLE READ;
CREATE SCHEMA IF NOT EXISTS dm;
CREATE TABLE IF NOT EXISTS dm.characters_by_location_status (
    location_name text NOT NULL,
    status text NOT NULL,
    character_count bigint NOT NULL CHECK (character_count > 0),
    episode_count_sum bigint NOT NULL CHECK (episode_count_sum >= 0),
    PRIMARY KEY (location_name, status)
);
CREATE TABLE IF NOT EXISTS dm.character_mart_state (
    id integer PRIMARY KEY,
    location_name text NOT NULL,
    status text NOT NULL,
    episode_count integer NOT NULL CHECK (episode_count >= 0)
);
LOCK TABLE dm.character_mart_state IN SHARE ROW EXCLUSIVE MODE;
CREATE INDEX IF NOT EXISTS character_mart_state_group_idx
    ON dm.character_mart_state (location_name, status) INCLUDE (episode_count);

CREATE TEMP TABLE current_details ON COMMIT DROP AS
SELECT id, coalesce(nullif(btrim(location_name), ''), 'unknown') AS location_name,
       coalesce(nullif(btrim(status), ''), 'unknown') AS status, episode_count
FROM ods.characters;
ALTER TABLE current_details ADD PRIMARY KEY (id);

CREATE TEMP TABLE changed_ids ON COMMIT DROP AS
SELECT coalesce(n.id, o.id) AS id
FROM current_details n FULL JOIN dm.character_mart_state o USING (id)
WHERE n.id IS NULL OR o.id IS NULL
   OR (n.location_name, n.status, n.episode_count)
      IS DISTINCT FROM (o.location_name, o.status, o.episode_count);

CREATE TEMP TABLE affected_groups ON COMMIT DROP AS
SELECT location_name, status FROM dm.character_mart_state JOIN changed_ids USING (id)
UNION
SELECT location_name, status FROM current_details JOIN changed_ids USING (id);

DELETE FROM dm.character_mart_state o USING changed_ids c
WHERE o.id = c.id AND NOT EXISTS (SELECT 1 FROM current_details n WHERE n.id = c.id);
INSERT INTO dm.character_mart_state
SELECT n.* FROM current_details n JOIN changed_ids USING (id)
ON CONFLICT (id) DO UPDATE SET location_name = excluded.location_name,
    status = excluded.status, episode_count = excluded.episode_count;

CREATE TEMP TABLE recalculated ON COMMIT DROP AS
SELECT g.location_name, g.status, a.character_count, a.episode_count_sum
FROM affected_groups g
CROSS JOIN LATERAL (
    SELECT count(*) AS character_count, sum(d.episode_count) AS episode_count_sum
    FROM dm.character_mart_state d
    WHERE d.location_name = g.location_name AND d.status = g.status
) a;

WITH removed AS (
    DELETE FROM dm.characters_by_location_status m USING recalculated r
    WHERE (m.location_name, m.status) = (r.location_name, r.status)
      AND r.character_count = 0
    RETURNING 1
), written AS (
    INSERT INTO dm.characters_by_location_status AS m
    SELECT * FROM recalculated WHERE character_count > 0
    ON CONFLICT (location_name, status) DO UPDATE SET
        character_count = excluded.character_count, episode_count_sum = excluded.episode_count_sum
    WHERE (m.character_count, m.episode_count_sum)
          IS DISTINCT FROM (excluded.character_count, excluded.episode_count_sum)
    RETURNING 1
)
SELECT (SELECT count(*) FROM changed_ids) AS changed_details,
       (SELECT count(*) FROM affected_groups) AS affected_groups,
       (SELECT count(*) FROM written) AS upserted_groups,
       (SELECT count(*) FROM removed) AS deleted_groups;
COMMIT;
SELECT pg_advisory_unlock(31003, 1);

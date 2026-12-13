\set ON_ERROR_STOP on
-- Same one-group recomputation as the LATERAL aggregate in refresh.sql.
-- Replicate each real detail 200 times, only inside this psql session.
SET max_parallel_workers_per_gather = 0;
SET temp_buffers = '32MB';
SET plan_cache_mode = force_custom_plan;
CREATE TEMP TABLE benchmark_details AS
SELECT location_name, status, episode_count
FROM dm.character_mart_state CROSS JOIN generate_series(1, 200);
VACUUM (ANALYZE) benchmark_details;
SELECT count(*) AS benchmark_rows FROM benchmark_details;

PREPARE group_recompute AS
SELECT count(*) AS character_count, sum(d.episode_count) AS episode_count_sum
FROM benchmark_details d WHERE location_name = $1 AND status = $2;

\echo BEFORE: warm-up and five measured executions
EXECUTE group_recompute('Earth (Homework Dimension)', 'Dead') \gset baseline_
SELECT :baseline_character_count AS character_count, :baseline_episode_count_sum AS episode_count_sum;
SELECT 'EXPLAIN (ANALYZE, BUFFERS) EXECUTE group_recompute(''Earth (Homework Dimension)'', ''Dead'')'
FROM generate_series(1, 5) \gexec

CREATE INDEX ON benchmark_details (location_name, status) INCLUDE (episode_count);
VACUUM (ANALYZE) benchmark_details;
\echo AFTER: warm-up and five measured executions
EXECUTE group_recompute('Earth (Homework Dimension)', 'Dead') \gset indexed_
SELECT :indexed_character_count AS character_count, :indexed_episode_count_sum AS episode_count_sum;
SELECT :baseline_character_count = :indexed_character_count
   AND :baseline_episode_count_sum = :indexed_episode_count_sum AS equal_result \gset
\if :equal_result
  \echo PASS: identical aggregate results
\else
  SELECT 1 / 0;
\endif
SELECT 'EXPLAIN (ANALYZE, BUFFERS) EXECUTE group_recompute(''Earth (Homework Dimension)'', ''Dead'')'
FROM generate_series(1, 5) \gexec

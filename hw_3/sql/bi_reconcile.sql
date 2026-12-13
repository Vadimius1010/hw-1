SELECT sum(character_count) AS characters, sum(episode_count_sum) AS appearances
FROM dm.characters_by_location_status
WHERE location_name = 'Earth (Homework Dimension)';

SELECT status, sum(character_count) AS characters
FROM dm.characters_by_location_status
WHERE location_name = 'Earth (Homework Dimension)'
GROUP BY status ORDER BY status;

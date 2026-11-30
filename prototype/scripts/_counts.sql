SELECT 'runs' AS t, count(*) FROM runs
UNION ALL SELECT 'signals', count(*) FROM signals
UNION ALL SELECT 'comments', count(*) FROM comments;

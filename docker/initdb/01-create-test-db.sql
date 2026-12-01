-- Separate database used by the test-suite (see TEST_DATABASE_URL).
SELECT 'CREATE DATABASE vehicle_tracker_test'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'vehicle_tracker_test')\gexec

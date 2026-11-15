-- Fictional A-specific setup for the shared B catalog seed.
BEGIN IMMEDIATE;
INSERT INTO staff (username, can_suspend, can_review) VALUES ('demo', 1, 1)
ON CONFLICT (username) DO NOTHING;
INSERT INTO a_producer_contacts (producer_id, contact_address)
SELECT producer_id, 'producer-' || lower(producer_id) || '@brfn.example'
FROM producers WHERE producer_id = 'SUP-01'
ON CONFLICT (producer_id) DO NOTHING;
COMMIT;

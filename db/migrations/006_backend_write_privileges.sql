-- Apply this migration while connected as the backend database role.
-- The same role receives these grants and is checked by supabase.sh --check.
GRANT UPDATE, DELETE ON TABLE reviews TO CURRENT_USER;
GRANT UPDATE ON TABLE users, maintenance_requests TO CURRENT_USER;
GRANT INSERT ON TABLE equipment_types TO CURRENT_USER;
GRANT DELETE ON TABLE gym_equipment TO CURRENT_USER;

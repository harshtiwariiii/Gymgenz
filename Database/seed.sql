INSERT INTO roles (name, description) VALUES
  ('super_admin', 'Platform administrator'),
  ('gym_owner', 'Gym owner'),
  ('receptionist', 'Front desk operator'),
  ('trainer', 'Trainer'),
  ('member', 'Gym member')
ON CONFLICT (name) DO NOTHING;

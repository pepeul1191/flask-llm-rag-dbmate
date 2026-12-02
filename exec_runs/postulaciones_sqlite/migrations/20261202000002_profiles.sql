-- migrate:up

CREATE TABLE profiles (
  id INTEGER NOT NULL,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS profiles;

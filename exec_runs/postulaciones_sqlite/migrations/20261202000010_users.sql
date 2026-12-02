-- migrate:up

CREATE TABLE users (
  id INTEGER NOT NULL,
  email VARCHAR(255),
  password VARCHAR(255),
  reset_token VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  profile_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (profile_id) REFERENCES profiles (id)
);

-- migrate:down

DROP TABLE IF EXISTS users;

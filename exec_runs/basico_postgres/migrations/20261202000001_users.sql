-- migrate:up

CREATE TABLE users (
  id INTEGER NOT NULL,
  username VARCHAR(255),
  password VARCHAR(255),
  activation_key VARCHAR(255),
  reset_key VARCHAR(255),
  email VARCHAR(255),
  activated BOOLEAN,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS users;

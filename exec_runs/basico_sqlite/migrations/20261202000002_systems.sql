-- migrate:up

CREATE TABLE systems (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  repository VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS systems;

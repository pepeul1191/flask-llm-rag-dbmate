-- migrate:up

CREATE TABLE roles (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  system_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (system_id) REFERENCES systems (id)
);

-- migrate:down

DROP TABLE IF EXISTS roles;

-- migrate:up

CREATE TABLE specialisms (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS specialisms;

-- migrate:up

CREATE TABLE industries (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS industries;

-- migrate:up

CREATE TABLE publishers (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  logo VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS publishers;

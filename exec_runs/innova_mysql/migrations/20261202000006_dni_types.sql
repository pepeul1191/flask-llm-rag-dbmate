-- migrate:up

CREATE TABLE dni_types (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS dni_types;

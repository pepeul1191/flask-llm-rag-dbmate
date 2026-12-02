-- migrate:up

CREATE TABLE program_types (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS program_types;

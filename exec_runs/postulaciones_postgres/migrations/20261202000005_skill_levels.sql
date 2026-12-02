-- migrate:up

CREATE TABLE skill_levels (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS skill_levels;

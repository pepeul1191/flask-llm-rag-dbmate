-- migrate:up

CREATE TABLE carrere_grades (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS carrere_grades;

-- migrate:up

CREATE TABLE periods (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  init_date DATE,
  end_date DATE,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS periods;

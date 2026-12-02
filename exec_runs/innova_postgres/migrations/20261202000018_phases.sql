-- migrate:up

CREATE TABLE phases (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  init_date DATE,
  end_date DATE,
  delivery_deadline DATE,
  evaluation_deadline DATE,
  revaluation_deadline DATE,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (program_id) REFERENCES programs (id)
);

-- migrate:down

DROP TABLE IF EXISTS phases;

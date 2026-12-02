-- migrate:up

CREATE TABLE internal_workers (
  id INTEGER NOT NULL,
  worker_id INTEGER,
  code INTEGER,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS internal_workers;

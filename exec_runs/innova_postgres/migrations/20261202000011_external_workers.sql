-- migrate:up

CREATE TABLE external_workers (
  id INTEGER NOT NULL,
  worker_id INTEGER,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS external_workers;

-- migrate:up

CREATE TABLE internal_workers (
  id INT NOT NULL,
  worker_id INT,
  code INT,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS internal_workers;

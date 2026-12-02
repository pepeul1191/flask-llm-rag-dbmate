-- migrate:up

CREATE TABLE external_workers (
  id INT NOT NULL,
  worker_id INT,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS external_workers;

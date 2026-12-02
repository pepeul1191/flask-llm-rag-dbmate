-- migrate:up

CREATE TABLE mentors (
  id INTEGER NOT NULL,
  worker_id INTEGER,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS mentors;

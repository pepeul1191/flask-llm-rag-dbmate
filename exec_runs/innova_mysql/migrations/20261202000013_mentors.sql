-- migrate:up

CREATE TABLE mentors (
  id INT NOT NULL,
  worker_id INT,
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS mentors;

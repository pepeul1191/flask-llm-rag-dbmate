-- migrate:up

CREATE TABLE status_applications_students (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS status_applications_students;

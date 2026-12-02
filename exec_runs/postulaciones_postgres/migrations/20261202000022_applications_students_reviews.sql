-- migrate:up

CREATE TABLE applications_students_reviews (
  id INTEGER NOT NULL,
  applications_students_id INTEGER,
  points INTEGER,
  enviroment INTEGER,
  learning INTEGER,
  work_load INTEGER,
  title VARCHAR(255),
  comment VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  start TIMESTAMP,
  "end" TIMESTAMP,
  anonimous BOOLEAN,
  PRIMARY KEY (id),
  FOREIGN KEY (applications_students_id) REFERENCES applications_students (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_students_reviews;

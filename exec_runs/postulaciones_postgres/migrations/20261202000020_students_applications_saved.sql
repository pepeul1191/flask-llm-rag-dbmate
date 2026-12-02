-- migrate:up

CREATE TABLE students_applications_saved (
  id INTEGER NOT NULL,
  created DATE,
  student_id INTEGER,
  application_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

-- migrate:down

DROP TABLE IF EXISTS students_applications_saved;

-- migrate:up

CREATE TABLE applications_students (
  id INTEGER NOT NULL,
  application_id INTEGER,
  student_id INTEGER,
  status_applications_student_id INTEGER,
  notes VARCHAR(255),
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (application_id) REFERENCES applications (id),
  FOREIGN KEY (status_applications_student_id) REFERENCES status_applications_students (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_students;

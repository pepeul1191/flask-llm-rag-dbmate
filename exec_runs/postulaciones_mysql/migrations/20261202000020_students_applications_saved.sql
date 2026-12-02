-- migrate:up

CREATE TABLE students_applications_saved (
  id INT NOT NULL,
  created DATE,
  student_id INT,
  application_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

-- migrate:down

DROP TABLE IF EXISTS students_applications_saved;

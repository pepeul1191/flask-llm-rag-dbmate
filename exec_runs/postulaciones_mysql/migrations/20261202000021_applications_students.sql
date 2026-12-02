-- migrate:up

CREATE TABLE applications_students (
  id INT NOT NULL,
  application_id INT,
  student_id INT,
  status_applications_student_id INT,
  notes VARCHAR(255),
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (application_id) REFERENCES applications (id),
  FOREIGN KEY (status_applications_student_id) REFERENCES status_applications_students (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_students;

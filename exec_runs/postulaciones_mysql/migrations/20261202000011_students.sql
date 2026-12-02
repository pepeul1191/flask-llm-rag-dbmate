-- migrate:up

CREATE TABLE students (
  id INT NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  district_id INT,
  picture_url VARCHAR(255),
  summary VARCHAR(255),
  carrer_id INT,
  semester_id INT,
  user_id INT,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (carrer_id) REFERENCES carrers (id),
  FOREIGN KEY (semester_id) REFERENCES semesters (id),
  FOREIGN KEY (district_id) REFERENCES districts (id)
);

-- migrate:down

DROP TABLE IF EXISTS students;

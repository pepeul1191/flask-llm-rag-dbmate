-- migrate:up

CREATE TABLE students (
  id INTEGER NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  district_id INTEGER,
  picture_url VARCHAR(255),
  summary VARCHAR(255),
  carrer_id INTEGER,
  semester_id INTEGER,
  user_id INTEGER,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (carrer_id) REFERENCES carrers (id),
  FOREIGN KEY (semester_id) REFERENCES semesters (id),
  FOREIGN KEY (district_id) REFERENCES districts (id)
);

-- migrate:down

DROP TABLE IF EXISTS students;

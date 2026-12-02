-- migrate:up

CREATE TABLE experiences (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  enterprise VARCHAR(255),
  description VARCHAR(255),
  start_date DATE,
  end_date DATE,
  student_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id)
);

-- migrate:down

DROP TABLE IF EXISTS experiences;

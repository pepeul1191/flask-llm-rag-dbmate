-- migrate:up

CREATE TABLE links (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  url VARCHAR(255),
  student_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id)
);

-- migrate:down

DROP TABLE IF EXISTS links;

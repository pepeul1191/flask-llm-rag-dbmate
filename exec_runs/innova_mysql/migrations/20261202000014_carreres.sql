-- migrate:up

CREATE TABLE carreres (
  id INT NOT NULL,
  name VARCHAR(255),
  carrere_grade_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (carrere_grade_id) REFERENCES carrere_grades (id)
);

-- migrate:down

DROP TABLE IF EXISTS carreres;

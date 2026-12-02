-- migrate:up

CREATE TABLE students_skills_skill_levels (
  id INT NOT NULL,
  student_id INT,
  skill_id INT,
  skill_level_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (skill_id) REFERENCES skills (id),
  FOREIGN KEY (skill_level_id) REFERENCES skill_levels (id)
);

-- migrate:down

DROP TABLE IF EXISTS students_skills_skill_levels;

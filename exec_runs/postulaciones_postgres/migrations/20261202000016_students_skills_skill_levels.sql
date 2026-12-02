-- migrate:up

CREATE TABLE students_skills_skill_levels (
  id INTEGER NOT NULL,
  student_id INTEGER,
  skill_id INTEGER,
  skill_level_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (skill_id) REFERENCES skills (id),
  FOREIGN KEY (skill_level_id) REFERENCES skill_levels (id)
);

-- migrate:down

DROP TABLE IF EXISTS students_skills_skill_levels;

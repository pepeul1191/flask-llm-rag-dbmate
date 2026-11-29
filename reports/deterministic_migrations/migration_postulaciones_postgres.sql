-- migrate:up

CREATE TABLE carrers (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE profiles (
  id INTEGER NOT NULL,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id)
);

CREATE TABLE semesters (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE skills (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE skill_levels (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE status_applications_students (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE workdays (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE modalities (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE districts (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE users (
  id INTEGER NOT NULL,
  email VARCHAR(255),
  password VARCHAR(255),
  reset_token VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  profile_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (profile_id) REFERENCES profiles (id)
);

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

CREATE TABLE enterprises (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  ruc VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  website_url VARCHAR(255),
  description VARCHAR(255),
  address VARCHAR(255),
  picture_url VARCHAR(255),
  district_id INTEGER,
  sector_id INTEGER,
  size_id INTEGER,
  user_id INTEGER,
  created TIMESTAMP,
  updated TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (district_id) REFERENCES districts (id)
);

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

CREATE TABLE links (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  url VARCHAR(255),
  student_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id)
);

CREATE TABLE logs (
  id INTEGER NOT NULL,
  user_id INTEGER,
  description VARCHAR(255),
  created TIMESTAMP,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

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

CREATE TABLE applications (
  id INTEGER NOT NULL,
  title VARCHAR(255),
  description VARCHAR(255),
  benefits VARCHAR(255),
  functions VARCHAR(255),
  vacancies INTEGER,
  created TIMESTAMP,
  published TIMESTAMP,
  email_notification BOOLEAN,
  closed TIMESTAMP,
  salarry DECIMAL(10,2),
  is_draft BOOLEAN,
  modalities_id INTEGER,
  semester_id INTEGER,
  district_id INTEGER,
  workday_id INTEGER,
  enterprise_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (semester_id) REFERENCES semesters (id),
  FOREIGN KEY (enterprise_id) REFERENCES enterprises (id),
  FOREIGN KEY (modalities_id) REFERENCES modalities (id),
  FOREIGN KEY (district_id) REFERENCES districts (id),
  FOREIGN KEY (workday_id) REFERENCES workdays (id)
);

CREATE TABLE applications_skills (
  id INTEGER NOT NULL,
  application_id INTEGER,
  skill_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (skill_id) REFERENCES skills (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

CREATE TABLE applications_carrers (
  id INTEGER NOT NULL,
  application_id INTEGER,
  carrer_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (carrer_id) REFERENCES carrers (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

CREATE TABLE students_applications_saved (
  id INTEGER NOT NULL,
  created DATE,
  student_id INTEGER,
  application_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (student_id) REFERENCES students (id),
  FOREIGN KEY (application_id) REFERENCES applications (id)
);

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

CREATE TABLE applications_students_reviews (
  id INTEGER NOT NULL,
  applications_students_id INTEGER,
  points INTEGER,
  enviroment INTEGER,
  learning INTEGER,
  work_load INTEGER,
  title VARCHAR(255),
  comment VARCHAR(255),
  created TIMESTAMP,
  updated TIMESTAMP,
  start TIMESTAMP,
  end TIMESTAMP,
  anonimous BOOLEAN,
  PRIMARY KEY (id),
  FOREIGN KEY (applications_students_id) REFERENCES applications_students (id)
);

-- migrate:down

DROP TABLE IF EXISTS applications_students_reviews;
DROP TABLE IF EXISTS applications_students;
DROP TABLE IF EXISTS students_applications_saved;
DROP TABLE IF EXISTS applications_carrers;
DROP TABLE IF EXISTS applications_skills;
DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS students_skills_skill_levels;
DROP TABLE IF EXISTS logs;
DROP TABLE IF EXISTS links;
DROP TABLE IF EXISTS experiences;
DROP TABLE IF EXISTS enterprises;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS districts;
DROP TABLE IF EXISTS modalities;
DROP TABLE IF EXISTS workdays;
DROP TABLE IF EXISTS status_applications_students;
DROP TABLE IF EXISTS skill_levels;
DROP TABLE IF EXISTS skills;
DROP TABLE IF EXISTS semesters;
DROP TABLE IF EXISTS profiles;
DROP TABLE IF EXISTS carrers;

-- migrate:up

CREATE TABLE document_types (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE industries (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE specialisms (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE carrere_grades (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE program_types (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE dni_types (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE nations (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE periods (
  id INT NOT NULL,
  name VARCHAR(255),
  init_date DATE,
  end_date DATE,
  PRIMARY KEY (id)
);

CREATE TABLE externals (
  id INT NOT NULL,
  participant_id INT,
  PRIMARY KEY (id)
);

CREATE TABLE workers (
  id INT NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  user_id INT,
  PRIMARY KEY (id)
);

CREATE TABLE external_workers (
  id INT NOT NULL,
  worker_id INT,
  PRIMARY KEY (id)
);

CREATE TABLE internal_workers (
  id INT NOT NULL,
  worker_id INT,
  code INT,
  PRIMARY KEY (id)
);

CREATE TABLE mentors (
  id INT NOT NULL,
  worker_id INT,
  PRIMARY KEY (id)
);

CREATE TABLE carreres (
  id INT NOT NULL,
  name VARCHAR(255),
  carrere_grade_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (carrere_grade_id) REFERENCES carrere_grades (id)
);

CREATE TABLE programs (
  id INT NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  image_url VARCHAR(255),
  pdf_url VARCHAR(255),
  max_participant_team INT,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_type_id INT,
  period_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (period_id) REFERENCES periods (id),
  FOREIGN KEY (program_type_id) REFERENCES program_types (id)
);

CREATE TABLE participants (
  id INT NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  dni VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  dni_type_id INT,
  nation_id INT,
  user_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (dni_type_id) REFERENCES dni_types (id),
  FOREIGN KEY (nation_id) REFERENCES nations (id)
);

CREATE TABLE mentors_spcialisms (
  id INT NOT NULL,
  mentor_id INT,
  specialism_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (mentor_id) REFERENCES mentors (id),
  FOREIGN KEY (specialism_id) REFERENCES specialisms (id)
);

CREATE TABLE phases (
  id INT NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  init_date DATE,
  end_date DATE,
  delivery_deadline DATE,
  evaluation_deadline DATE,
  revaluation_deadline DATE,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (program_id) REFERENCES programs (id)
);

CREATE TABLE internals (
  id INT NOT NULL,
  code INT,
  participant_id INT,
  period_id INT,
  carrere_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (carrere_id) REFERENCES carreres (id),
  FOREIGN KEY (period_id) REFERENCES periods (id)
);

-- migrate:down

DROP TABLE IF EXISTS internals;
DROP TABLE IF EXISTS phases;
DROP TABLE IF EXISTS mentors_spcialisms;
DROP TABLE IF EXISTS participants;
DROP TABLE IF EXISTS programs;
DROP TABLE IF EXISTS carreres;
DROP TABLE IF EXISTS mentors;
DROP TABLE IF EXISTS internal_workers;
DROP TABLE IF EXISTS external_workers;
DROP TABLE IF EXISTS workers;
DROP TABLE IF EXISTS externals;
DROP TABLE IF EXISTS periods;
DROP TABLE IF EXISTS nations;
DROP TABLE IF EXISTS dni_types;
DROP TABLE IF EXISTS program_types;
DROP TABLE IF EXISTS carrere_grades;
DROP TABLE IF EXISTS specialisms;
DROP TABLE IF EXISTS industries;
DROP TABLE IF EXISTS document_types;

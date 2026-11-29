-- migrate:up

CREATE TABLE document_types (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE industries (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE specialisms (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE carrere_grades (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE program_types (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE dni_types (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE nations (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE periods (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  init_date DATE,
  end_date DATE,
  PRIMARY KEY (id)
);

CREATE TABLE externals (
  id INTEGER NOT NULL,
  participant_id INTEGER,
  PRIMARY KEY (id)
);

CREATE TABLE workers (
  id INTEGER NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  user_id INTEGER,
  PRIMARY KEY (id)
);

CREATE TABLE external_workers (
  id INTEGER NOT NULL,
  worker_id INTEGER,
  PRIMARY KEY (id)
);

CREATE TABLE internal_workers (
  id INTEGER NOT NULL,
  worker_id INTEGER,
  code INTEGER,
  PRIMARY KEY (id)
);

CREATE TABLE mentors (
  id INTEGER NOT NULL,
  worker_id INTEGER,
  PRIMARY KEY (id)
);

CREATE TABLE carreres (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  carrere_grade_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (carrere_grade_id) REFERENCES carrere_grades (id)
);

CREATE TABLE programs (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  image_url VARCHAR(255),
  pdf_url VARCHAR(255),
  max_participant_team INTEGER,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_type_id INTEGER,
  period_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (period_id) REFERENCES periods (id),
  FOREIGN KEY (program_type_id) REFERENCES program_types (id)
);

CREATE TABLE participants (
  id INTEGER NOT NULL,
  names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(255),
  dni VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  dni_type_id INTEGER,
  nation_id INTEGER,
  user_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (dni_type_id) REFERENCES dni_types (id),
  FOREIGN KEY (nation_id) REFERENCES nations (id)
);

CREATE TABLE mentors_spcialisms (
  id INTEGER NOT NULL,
  mentor_id INTEGER,
  specialism_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (mentor_id) REFERENCES mentors (id),
  FOREIGN KEY (specialism_id) REFERENCES specialisms (id)
);

CREATE TABLE phases (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  description VARCHAR(255),
  init_date DATE,
  end_date DATE,
  delivery_deadline DATE,
  evaluation_deadline DATE,
  revaluation_deadline DATE,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  program_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (program_id) REFERENCES programs (id)
);

CREATE TABLE internals (
  id INTEGER NOT NULL,
  code INTEGER,
  participant_id INTEGER,
  period_id INTEGER,
  carrere_id INTEGER,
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

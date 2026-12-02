-- migrate:up

CREATE TABLE employees (
  id INTEGER NOT NULL,
  last_name VARCHAR(255),
  first_name VARCHAR(255),
  title VARCHAR(255),
  title_of_courtesy VARCHAR(255),
  birth_date DATE,
  hire_date DATE,
  address VARCHAR(255),
  city VARCHAR(255),
  region VARCHAR(255),
  postal_code VARCHAR(255),
  country VARCHAR(255),
  home_phone VARCHAR(255),
  extension VARCHAR(255),
  notes VARCHAR(255),
  reports_to_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (reports_to_id) REFERENCES employees (id)
);

-- migrate:down

DROP TABLE IF EXISTS employees;

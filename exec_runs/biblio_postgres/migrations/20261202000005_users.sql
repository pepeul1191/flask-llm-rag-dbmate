-- migrate:up

CREATE TABLE users (
  id INTEGER NOT NULL,
  username VARCHAR(255),
  password VARCHAR(255),
  first_names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  birth_date DATE,
  profile_picture VARCHAR(255),
  sex BOOLEAN,
  reset_key VARCHAR(255),
  country_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (country_id) REFERENCES countries (id)
);

-- migrate:down

DROP TABLE IF EXISTS users;

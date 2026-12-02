-- migrate:up

CREATE TABLE countries (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  male_demonym VARCHAR(255),
  female_demonym VARCHAR(255),
  flag_image VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS countries;

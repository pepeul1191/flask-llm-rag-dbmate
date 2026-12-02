-- migrate:up

CREATE TABLE authors (
  id INT NOT NULL,
  full_name VARCHAR(255),
  birth_date DATE,
  image VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS authors;

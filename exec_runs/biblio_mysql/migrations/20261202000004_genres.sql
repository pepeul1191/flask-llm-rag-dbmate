-- migrate:up

CREATE TABLE genres (
  id INT NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

-- migrate:down

DROP TABLE IF EXISTS genres;

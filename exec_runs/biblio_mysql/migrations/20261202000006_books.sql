-- migrate:up

CREATE TABLE books (
  id INT NOT NULL,
  title VARCHAR(255),
  isbn VARCHAR(255),
  pages INT,
  publication_year INT,
  edition_year INT,
  synopsis VARCHAR(255),
  cover_image VARCHAR(255),
  pdf VARCHAR(255),
  publisher_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (publisher_id) REFERENCES publishers (id)
);

-- migrate:down

DROP TABLE IF EXISTS books;

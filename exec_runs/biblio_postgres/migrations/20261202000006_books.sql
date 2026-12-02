-- migrate:up

CREATE TABLE books (
  id INTEGER NOT NULL,
  title VARCHAR(255),
  isbn VARCHAR(255),
  pages INTEGER,
  publication_year INTEGER,
  edition_year INTEGER,
  synopsis VARCHAR(255),
  cover_image VARCHAR(255),
  pdf VARCHAR(255),
  publisher_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (publisher_id) REFERENCES publishers (id)
);

-- migrate:down

DROP TABLE IF EXISTS books;

-- migrate:up

CREATE TABLE books_authors (
  id INTEGER NOT NULL,
  book_id INTEGER,
  author_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (book_id) REFERENCES books (id),
  FOREIGN KEY (author_id) REFERENCES authors (id)
);

-- migrate:down

DROP TABLE IF EXISTS books_authors;

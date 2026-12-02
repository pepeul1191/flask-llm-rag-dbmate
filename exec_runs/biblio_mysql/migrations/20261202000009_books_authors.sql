-- migrate:up

CREATE TABLE books_authors (
  id INT NOT NULL,
  book_id INT,
  author_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (book_id) REFERENCES books (id),
  FOREIGN KEY (author_id) REFERENCES authors (id)
);

-- migrate:down

DROP TABLE IF EXISTS books_authors;

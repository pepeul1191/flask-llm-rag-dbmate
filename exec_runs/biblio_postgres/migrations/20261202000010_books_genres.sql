-- migrate:up

CREATE TABLE books_genres (
  id INTEGER NOT NULL,
  book_id INTEGER,
  genre_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (book_id) REFERENCES books (id),
  FOREIGN KEY (genre_id) REFERENCES genres (id)
);

-- migrate:down

DROP TABLE IF EXISTS books_genres;

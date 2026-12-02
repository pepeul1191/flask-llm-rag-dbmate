-- migrate:up

CREATE TABLE reviews (
  id INTEGER NOT NULL,
  rating INTEGER,
  comment VARCHAR(255),
  review_date TIMESTAMP,
  user_id INTEGER,
  book_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (book_id) REFERENCES books (id)
);

-- migrate:down

DROP TABLE IF EXISTS reviews;

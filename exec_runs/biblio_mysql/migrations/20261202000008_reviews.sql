-- migrate:up

CREATE TABLE reviews (
  id INT NOT NULL,
  rating INT,
  comment VARCHAR(255),
  review_date TIMESTAMP,
  user_id INT,
  book_id INT,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id),
  FOREIGN KEY (book_id) REFERENCES books (id)
);

-- migrate:down

DROP TABLE IF EXISTS reviews;

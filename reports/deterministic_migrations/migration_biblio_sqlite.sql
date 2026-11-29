-- migrate:up

CREATE TABLE countries (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  male_demonym VARCHAR(255),
  female_demonym VARCHAR(255),
  flag_image VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE publishers (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  logo VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE authors (
  id INTEGER NOT NULL,
  full_name VARCHAR(255),
  birth_date DATE,
  image VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE genres (
  id INTEGER NOT NULL,
  name VARCHAR(255),
  PRIMARY KEY (id)
);

CREATE TABLE users (
  id INTEGER NOT NULL,
  username VARCHAR(255),
  password VARCHAR(255),
  first_names VARCHAR(255),
  last_names VARCHAR(255),
  email VARCHAR(255),
  birth_date DATE,
  profile_picture VARCHAR(255),
  sex BOOLEAN,
  reset_key VARCHAR(255),
  country_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (country_id) REFERENCES countries (id)
);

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

CREATE TABLE devices (
  id INTEGER NOT NULL,
  brand VARCHAR(255),
  type VARCHAR(255),
  user_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users (id)
);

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

CREATE TABLE books_authors (
  id INTEGER NOT NULL,
  book_id INTEGER,
  author_id INTEGER,
  PRIMARY KEY (id),
  FOREIGN KEY (book_id) REFERENCES books (id),
  FOREIGN KEY (author_id) REFERENCES authors (id)
);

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
DROP TABLE IF EXISTS books_authors;
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS devices;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS genres;
DROP TABLE IF EXISTS authors;
DROP TABLE IF EXISTS publishers;
DROP TABLE IF EXISTS countries;

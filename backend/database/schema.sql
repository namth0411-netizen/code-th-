CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY CHECK(user_id > 0)
);
CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY CHECK(movie_id > 0),
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    genres TEXT NOT NULL,
    poster_url TEXT
);
CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL REFERENCES users(user_id),
    movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    rating INTEGER NOT NULL CHECK(typeof(rating) = 'integer' AND rating BETWEEN 1 AND 5),
    rated_at INTEGER NOT NULL,
    source TEXT NOT NULL CHECK(source IN ('web','dataset')),
    PRIMARY KEY(user_id, movie_id)
);
CREATE INDEX IF NOT EXISTS ratings_movie ON ratings(movie_id);

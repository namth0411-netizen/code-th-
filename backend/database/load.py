import argparse
import csv
import json
from pathlib import Path

from backend.database import connection, init_db

GENRES = ("unknown|Action|Adventure|Animation|Children's|Comedy|Crime|Documentary|"
          "Drama|Fantasy|Film-Noir|Horror|Musical|Mystery|Romance|Sci-Fi|Thriller|War|Western").split("|")


def import_data(db, folder):
    with (folder / "u.item").open(encoding="latin1") as stream:
        for line in stream:
            fields = line.rstrip().split("|")
            genres = [g for g, flag in zip(GENRES, fields[5:], strict=True) if flag == "1"]
            db.execute("""
                INSERT INTO movies(movie_id,title,genres) VALUES(?,?,?)
                ON CONFLICT(movie_id) DO UPDATE SET title=excluded.title, genres=excluded.genres
            """, (int(fields[0]), fields[1], json.dumps(genres)))

    with (folder / "u.data").open() as stream:
        for line in stream:
            user, movie, rating, timestamp = map(int, line.split())
            db.execute("INSERT OR IGNORE INTO users VALUES(?)", (user,))
            db.execute("""
                INSERT INTO ratings VALUES(?,?,?,?,'dataset')
                ON CONFLICT(user_id,movie_id) DO UPDATE SET
                rating=excluded.rating, rated_at=excluded.rated_at WHERE source='dataset'
            """, (user, movie, rating, timestamp))


def load_posters(db, path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            db.execute("UPDATE movies SET poster_url=? WHERE movie_id=?",
                       (row["poster_url"].strip() or None, int(row["movie_id"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--posters", type=Path)
    args = parser.parse_args()
    init_db()
    with connection() as db:
        import_data(db, args.folder)
        posters = args.posters or Path("data/movie_posters.csv")
        if args.posters or posters.exists():
            load_posters(db, posters)

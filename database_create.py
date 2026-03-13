import duckdb
import os
import pandas as pd


if os.path.exists("films.duckdb"):
    os.remove("films.duckdb")

con = duckdb.connect("films.duckdb")
csvs_list = [
    "dataset/temporary/films_success.csv", 
    "dataset/temporary/films_success2.csv", 
    "dataset/temporary/films_success_3.csv", 
    "dataset/temporary/films_success4.csv"
    ]
omd_data = pd.DataFrame()
for i in csvs_list:
    df = pd.read_csv(i)
    omd_data = pd.concat([omd_data,df])

con.execute("CREATE SEQUENCE fact_revenue_seq START 1;")
con.execute("""
CREATE TABLE fact_revenue (
  fact_id BIGINT DEFAULT nextval('fact_revenue_seq'),
  movie_id INT,
  date_id INT,
  revenue DOUBLE,
  theaters BIGINT
);
""")
con.execute("CREATE UNIQUE INDEX ux_fact_movie_date ON fact_revenue(movie_id, date_id);")

con.execute("CREATE SEQUENCE dim_movie_seq START 1;")
con.execute("""
CREATE TABLE dim_movie (
  movie_id INT DEFAULT nextval('dim_movie_seq'),
  imdb_id VARCHAR,
  title VARCHAR,
  production_year INT,
  raw_genre VARCHAR,
  director VARCHAR,
  distributor VARCHAR,
  imdb_rating DOUBLE,
  imdb_votes BIGINT
);
""")

con.execute("""
CREATE TABLE dim_date (
  date_id INT, -- YYYYMMDD
  date DATE,
  year INT,
  month INT,
  day INT,
  day_of_week VARCHAR
);
""")

con.execute("CREATE SEQUENCE dim_genre_seq START 1;")
con.execute("""
CREATE TABLE dim_genre(
  genre_id INT DEFAULT nextval('dim_genre_seq'),
  genre VARCHAR
);
""")

con.execute("""
CREATE TABLE bridge_movie_genre (
  movie_id INT,
  genre_id INT
);
""")

con.execute("CREATE UNIQUE INDEX ux_dim_genre_genre ON dim_genre(genre);")
con.execute("CREATE UNIQUE INDEX ux_dim_movie_movie_id ON dim_movie(movie_id);")
con.execute("CREATE UNIQUE INDEX ux_dim_genre_genre_id ON dim_genre(genre_id);")
con.execute("CREATE UNIQUE INDEX ux_dim_movie_imdb_id ON dim_movie(imdb_id);")

unique_genres = (
    omd_data["Genre"]
    .dropna()
    .str.split(",")
    .explode()
    .str.strip()
    .str.lower()
    .replace("", pd.NA)
    .dropna()
    .unique()
)
dim_genre_df = pd.DataFrame({"genre": unique_genres})
con.register("dim_genre_df", dim_genre_df)

con.execute("""
    INSERT INTO dim_genre(genre)
    SELECT genre FROM dim_genre_df
    """)

con.execute("""
CREATE TABLE staging_revenue AS
SELECT * FROM read_csv_auto('dataset/cleaned_revenues_per_day.csv')
""")

con.register("omd_data", omd_data)
con.execute("""
INSERT INTO dim_movie (
    imdb_id,
    title,
    production_year,
    raw_genre,
    director,
    distributor,
    imdb_rating,
    imdb_votes
)
SELECT
    t.imdbID,
    t.Title,
    TRY_CAST(t.Year AS INT) AS production_year,
    t.Genre,
    t.Director,
    s.distributor,
    TRY_CAST(t.imdbRating AS DOUBLE) AS imdb_rating,
    TRY_CAST(replace(t.imdbVotes, ',', '') AS BIGINT) AS imdb_votes
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY imdbID ORDER BY Title) AS rn
    FROM omd_data
    WHERE imdbID IS NOT NULL
) t
LEFT JOIN (
    SELECT
        lower(trim(title)) AS title_key,
        MIN(distributor) AS distributor
    FROM staging_revenue
    GROUP BY lower(trim(title))
) s
    ON lower(trim(t.Title)) = s.title_key
WHERE t.rn = 1;
""")

con.execute("""
INSERT INTO bridge_movie_genre (movie_id, genre_id)
SELECT DISTINCT
  m.movie_id,
  g.genre_id
FROM dim_movie m
JOIN UNNEST(string_split(m.raw_genre, ',')) AS t(gen) ON TRUE
JOIN dim_genre g
  ON g.genre = lower(TRIM(t.gen))
WHERE m.raw_genre IS NOT NULL
  AND TRIM(t.gen) <> '';
""")

con.execute("""
INSERT INTO dim_date (date_id, date, year, month, day, day_of_week)
SELECT
  CAST(STRFTIME(d, '%Y%m%d') AS INT) AS date_id,
  d AS date,
  EXTRACT(year  FROM d)::INT  AS year,
  EXTRACT(month FROM d)::INT  AS month,
  EXTRACT(day   FROM d)::INT  AS day,
  STRFTIME(d, '%A')           AS day_of_week
FROM (
  SELECT DISTINCT TRY_CAST(date AS DATE) AS d
  FROM staging_revenue
  WHERE date IS NOT NULL
) x
WHERE d IS NOT NULL;
""")

con.execute("""INSERT INTO fact_revenue (movie_id, date_id, revenue, theaters)
SELECT
  m.movie_id,
  d.date_id,
  s.revenue,
  s.theaters
FROM staging_revenue s
JOIN dim_movie m ON lower(trim(m.title)) = lower(trim(s.title))
JOIN dim_date  d ON d.date  = s.date::DATE;""")



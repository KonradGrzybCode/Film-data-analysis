# Film Data Analysis

A small end-to-end data engineering and analytics project built around daily box office revenue data and movie metadata from the OMDb API.

The goal of the project is to ingest a daily revenue dataset, enrich it with external movie information, design a simple dimensional model, and use that model for analytical exploration and ranking-oriented reporting.

¡Warning! The README is written in English to make the project accessible to everyone. The analysis itself, however, is in Polish - because, as Mikołaj Rej once wrote, “Poles are not geese; they have their own language.”

## Project goal

This project was created as a practical data task focused on:

- cleaning raw box office data,
- enriching movie records with OMDb API data,
- building a simple dimensional model in DuckDB,
- performing exploratory analysis in Jupyter Notebook,
- presenting ranking-style insights about movie revenues, distributors, genres, and IMDb ratings.

## Data sources

The project uses two main sources:

1. **`revenues_per_day.csv`**  
   Daily revenue data for movies, including date, title, revenue, theaters, and distributor.

2. **OMDb API**  
   Additional movie metadata such as IMDb ID, year, genre, director, IMDb rating, and IMDb votes.

## End-to-end pipeline

The pipeline is split into three Python scripts and one analytical notebook:

### 1. `revenues_clear.py`
Cleans the raw revenue dataset by:
- removing rows with missing values,
- removing rows with invalid distributors (`-`),
- validating dates and removing out-of-range records.

### 2. `omdb_fetcher.py`
Fetches movie metadata from the OMDb API by title:
> Note: The free API key has a limited number of daily queries, so I used multiple keys.
- supports multiple API keys,
- automatically switches keys when request limits are reached,
- stores successful, failed, and remaining records into separate CSV files.

### 3. `database_create.py`
Builds the analytical database in DuckDB:
- loads cleaned revenue data,
- loads OMDb-enriched movie data,
- creates fact and dimension tables,
- populates bridge tables for multi-genre relationships,
- prepares the final model for analysis.

### 4. `documentation.ipynb`
Contains the analytical and presentation layer of the project:
- data model walkthrough,
- table inspection,
- revenue rankings,
- distributor analysis,
- genre analysis,
- IMDb rating vs revenue analysis,
- exported HTML version for easy sharing.

## Data model

The project uses a simple dimensional model.

### Fact table
- **`fact_revenue`** – daily revenue and theater counts per movie and date.

### Dimension tables
- **`dim_movie`** – movie-level attributes such as title, IMDb ID, year, genres, director, distributor, IMDb rating, and IMDb votes.
- **`dim_date`** – calendar attributes for each date.
- **`dim_genre`** – normalized genre dimension.

### Bridge table
- **`bridge_movie_genre`** – supports the many-to-many relationship between movies and genres.

## ERD

The entity relationship diagram is available in the repository:

- `diagram_erd.png`

## Main analyses included

The notebook focuses on several practical ranking and relationship checks, for example:

- Top 20 movies by total box office revenue,
- distributor ranking by total and average revenue,
- distributor efficiency comparison,
- genre share in total box office,
- average revenue per genre,
- relationship between IMDb rating and revenue,
- relationship between IMDb vote count and revenue.

## Example insights

A few observations from the current analysis:

- Disney dominates the top-grossing movie ranking.
- Distributor scale does not automatically mean the highest average revenue per title.
- Genre totals and average revenue per movie can lead to different conclusions.
- Higher IMDb-rated movies tend to have higher average revenue, although the relationship is not perfectly linear.


## Dashboard

The project also includes a simple interactive dashboard built with Streamlit, based on the dimensional model stored in `films.duckdb`.

To run the dashboard locally:

```bash
pip install -r requirements.txt
streamlit run dashboard.py
```
To close the dashboard click in terminal: "ctrl + c"

## Repository structure

```text
Film-data-analysis/
├── README.md
├── requirements.txt
├── revenues_clear.py
├── omdb_fetcher.py
├── database_create.py
├── dashboard.py
├── documentation.ipynb
├── documentation.html
├── diagram_erd.png
└── .gitignore
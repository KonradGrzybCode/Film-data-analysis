import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st


st.set_page_config(page_title="Film Revenue Dashboard", layout="wide")


@st.cache_resource
def get_connection():
    return duckdb.connect("films.duckdb", read_only=True)


@st.cache_data
def load_filter_options():
    con = get_connection()

    years = con.execute("""
        SELECT DISTINCT production_year
        FROM dim_movie
        WHERE production_year IS NOT NULL
        ORDER BY production_year
    """).fetchdf()["production_year"].astype(int).tolist()

    genres = con.execute("""
        SELECT genre
        FROM dim_genre
        ORDER BY genre
    """).fetchdf()["genre"].tolist()

    return years, genres


def build_where_clause(selected_years, selected_genres):
    conditions = []

    if selected_years:
        years_str = ",".join(map(str, selected_years))
        conditions.append(f"g.production_year IN ({years_str})")

    if selected_genres:
        genres_str = ",".join("'" + g.replace("'", "''") + "'" for g in selected_genres)
        conditions.append(f"g.genre IN ({genres_str})")

    if not conditions:
        return ""

    return "WHERE " + " AND ".join(conditions)


@st.cache_data
def load_base_data(selected_years, selected_genres):
    con = get_connection()
    where_sql = build_where_clause(selected_years, selected_genres)

    query = f"""
    WITH movie_revenue AS (
        SELECT
            m.movie_id,
            m.title,
            m.production_year,
            m.imdb_rating,
            m.distributor,
            SUM(f.revenue) AS total_revenue
        FROM fact_revenue f
        JOIN dim_movie m
            ON f.movie_id = m.movie_id
        GROUP BY
            m.movie_id,
            m.title,
            m.production_year,
            m.imdb_rating,
            m.distributor
    ),
    movie_genres AS (
        SELECT
            mr.movie_id,
            mr.title,
            mr.production_year,
            mr.imdb_rating,
            mr.distributor,
            mr.total_revenue,
            dg.genre
        FROM movie_revenue mr
        LEFT JOIN bridge_movie_genre bmg
            ON mr.movie_id = bmg.movie_id
        LEFT JOIN dim_genre dg
            ON bmg.genre_id = dg.genre_id
    )
    SELECT *
    FROM movie_genres g
    {where_sql}
    """

    return con.execute(query).fetchdf()


def prepare_movie_level(df):
    movie_level = (
        df.groupby(
            ["movie_id", "title", "imdb_rating", "distributor"],
            as_index=False
        )["total_revenue"]
        .max()
    )

    movie_level["rating_bucket"] = pd.cut(
        movie_level["imdb_rating"],
        bins=[0, 5, 6, 7, 8, 10],
        labels=["<5", "5-6", "6-7", "7-8", "8+"],
        include_lowest=True
    )

    return movie_level


def format_currency(value):
    return f"${value:,.0f}"


st.title("Film Revenue Dashboard")
st.caption("Interactive dashboard based on the final DuckDB dimensional model.")

years, genres = load_filter_options()

selected_years = st.sidebar.multiselect("Production year", years)
selected_genres = st.sidebar.multiselect("Genre", genres)

df = load_base_data(selected_years, selected_genres)

if df.empty:
    st.warning("No data for selected filters.")
    st.stop()

movie_level = prepare_movie_level(df)

total_revenue = movie_level["total_revenue"].sum()
movies_count = movie_level["movie_id"].nunique()
avg_revenue = movie_level["total_revenue"].mean()

top_distributor_df = (
    movie_level.groupby("distributor", dropna=False)["total_revenue"]
    .sum()
    .sort_values(ascending=False)
    .reset_index()
)

top_distributor = (
    top_distributor_df.iloc[0]["distributor"]
    if not top_distributor_df.empty
    else "N/A"
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total revenue", format_currency(total_revenue))
col2.metric("Movies", f"{movies_count:,}")
col3.metric("Avg revenue per movie", format_currency(avg_revenue))
col4.metric("Top distributor", str(top_distributor))

top_movies = (
    movie_level[["title", "total_revenue"]]
    .sort_values("total_revenue", ascending=False)
    .head(10)
    .reset_index(drop=True)
)

top_distributors = (
    movie_level.groupby("distributor", dropna=False)["total_revenue"]
    .sum()
    .reset_index()
    .sort_values("total_revenue", ascending=False)
    .head(10)
)

genre_revenue = (
    df.dropna(subset=["genre"])
    .groupby("genre")["total_revenue"]
    .sum()
    .reset_index()
    .sort_values("total_revenue", ascending=False)
    .head(10)
)

rating_bucket = (
    movie_level.groupby("rating_bucket", observed=False)["total_revenue"]
    .mean()
    .reset_index()
)

left_col, right_col = st.columns(2)

with left_col:
    st.subheader("Top 10 Movies")
    st.dataframe(
        top_movies.assign(
            total_revenue=top_movies["total_revenue"].map(format_currency)
        ),
        use_container_width=True,
        hide_index=True
    )

with right_col:
    st.subheader("Top 10 Distributors")
    st.dataframe(
        top_distributors.assign(
            total_revenue=top_distributors["total_revenue"].map(format_currency)
        ),
        use_container_width=True,
        hide_index=True
    )

left_chart, right_chart = st.columns(2)

with left_chart:
    st.subheader("Revenue by Genre")

    fig, ax = plt.subplots()
    ax.barh(genre_revenue["genre"], genre_revenue["total_revenue"])
    ax.invert_yaxis()
    ax.set_xlabel("Revenue")
    ax.set_ylabel("Genre")
    st.pyplot(fig)

with right_chart:
    st.subheader("Average Revenue by IMDb Rating Bucket")

    fig, ax = plt.subplots()
    ax.bar(
        rating_bucket["rating_bucket"].astype(str),
        rating_bucket["total_revenue"]
    )
    ax.set_xlabel("IMDb rating bucket")
    ax.set_ylabel("Average revenue")
    st.pyplot(fig)
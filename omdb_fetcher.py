import os
from typing import List, Dict, Optional

import pandas as pd
import requests
from dotenv import load_dotenv


load_dotenv()

API_LINK = "http://www.omdbapi.com/?apikey="
raw_keys = [os.getenv(f"API_KEY_{i}") for i in range(1, 100)]
API_KEYS = [k for k in raw_keys if k]

class OMDbClient:
    """Client for communicating with the OMDb API."""

    def __init__(self, api_key: str, api_url: str = API_LINK):
        if not api_key:
            raise ValueError("API_KEY missing in environment variables.")
        self.api_key = api_key
        self.api_url = api_url
        self.requests_count = 0

    def set_api_key(self, api_key: str) -> None:
        """Change the API key."""
        self.api_key = api_key

    def get_movie_data(self, title: str) -> Optional[Dict]:
        """
        Retrieves movie data from the OMDb API based on the title.

        :param title: Movie title
        :return: Dictionary with data or None if not found
        """
        url = f"{self.api_url}{self.api_key}&t={title}"
        try:
            response = requests.get(url, timeout=10)
            self.requests_count += 1
            if response.status_code == 200 or response.status_code == 401:
                return response.json()
        except requests.RequestException:
            return None
        return None


def save_and_exit(results, failed_titles, processed_titles, df, success_csv, failed_csv, left_csv):
    """Save all current data and exit program."""
    if results:
        pd.json_normalize(results).to_csv(success_csv, index=False, encoding="utf-8")
    if failed_titles:
        pd.DataFrame(failed_titles, columns=["title"]).to_csv(failed_csv, index=False, encoding="utf-8")
    left_df = df[~df["title"].isin(processed_titles)]
    left_df.to_csv(left_csv, index=False, encoding="utf-8")
    print("Wyczerpano wszystkie klucze API – dane zapisane.")
    raise SystemExit


def process_movies(
    input_csv: str,
    success_csv: str,
    failed_csv: str,
    left_csv: str,
    client: OMDbClient,
    chunk_size: int = 20
) -> None:
    """
    Processes movie titles from a CSV file, retrieves data from the API,
    and saves the results, errors, and remaining movies to CSV files.
    Saves partial results every `chunk_size` successful rows.
    """
    df = pd.read_csv(input_csv, encoding="utf-8")
    results: List[Dict] = []
    failed_titles: List[str] = []
    processed_titles: List[str] = []

    key_index = 0

    for idx, title in enumerate(df["title"], start=1):
        print(f"Przetwarzanie {idx}/{len(df)}: {title}")
        data = client.get_movie_data(title)

        if not data:
            failed_titles.append(title)
        elif data.get("Response") == "False":
            error = data.get("Error", "")
            if "Invalid API key" in error:
                save_and_exit(results, failed_titles, processed_titles, df, success_csv, failed_csv, left_csv)
            elif "Request limit reached" in error:
                key_index += 1
                if key_index >= len(API_KEYS):
                    save_and_exit(results, failed_titles, processed_titles, df, success_csv, failed_csv, left_csv)
                client.set_api_key(API_KEYS[key_index])
                print(f"Przełączono na kolejny klucz API: {key_index+1}")
                data = client.get_movie_data(title)
                if data and data.get("Response") == "True" and "imdbID" in data:
                    results.append(data)
                    processed_titles.append(title)
                else:
                    failed_titles.append(title)
            else:
                failed_titles.append(title)
        elif data.get("Response") == "True" and "imdbID" in data:
            results.append(data)
            processed_titles.append(title)
        else:
            failed_titles.append(title)

        # Zapis co chunk_size udanych rekordów
        if len(results) % chunk_size == 0 and results:
            pd.json_normalize(results).to_csv(success_csv, index=False, encoding="utf-8")
            print(f"Zapisano częściowe wyniki po {len(results)} udanych zapytaniach.")

    # Final save
    if results:
        pd.json_normalize(results).to_csv(success_csv, index=False, encoding="utf-8")
    if failed_titles:
        pd.DataFrame(failed_titles, columns=["title"]).to_csv(failed_csv, index=False, encoding="utf-8")
    left_df = df[~df["title"].isin(processed_titles)]
    left_df.to_csv(left_csv, index=False, encoding="utf-8")

    print(f"Liczba zapytań wysłanych: {client.requests_count}")


if __name__ == "__main__":
    if not API_KEYS:
        raise SystemExit("Brak dostępnych API_KEY w pliku .env")

    client = OMDbClient(API_KEYS[0])
    process_movies(
        input_csv="dataset/films_left.csv",
        success_csv="dataset/films_success.csv",
        failed_csv="dataset/films_failed.csv",
        left_csv="dataset/films_leftt.csv",
        client=client,
        chunk_size=20
    )

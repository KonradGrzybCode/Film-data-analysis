import os
from typing import Any

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()


class OMDbClientError(Exception):
    """General OMDb/API client error."""


class OMDbKeyExhaustedError(OMDbClientError):
    """Raised when all API keys are exhausted or invalid."""


class OMDbNotFoundError(OMDbClientError):
    """Raised when movie was not found in OMDb."""


class OMDbClient:
    BASE_URL = "https://www.omdbapi.com/"

    def __init__(self, timeout: int = 10) -> None:
        self.api_keys = self._load_api_keys()
        self.key_index = 0
        self.session = requests.Session()
        self.timeout = timeout

    @staticmethod
    def _load_api_keys() -> list[str]:
        keys = [os.getenv(f"API_KEY_{i}") for i in range(1, 100)]
        keys = [key for key in keys if key]

        if not keys:
            raise ValueError("No API keys found in .env file.")

        return keys

    @property
    def current_api_key(self) -> str:
        return self.api_keys[self.key_index]

    def _switch_to_next_key(self) -> bool:
        if self.key_index + 1 >= len(self.api_keys):
            return False

        self.key_index += 1
        return True

    def fetch_by_title(self, title: str) -> dict[str, Any]:
        while True:
            params = {
                "apikey": self.current_api_key,
                "t": title,
            }

            try:
                response = self.session.get(
                    self.BASE_URL,
                    params=params,
                    timeout=self.timeout,
                )
                data = response.json()
            except requests.RequestException as exc:
                raise OMDbClientError(f"Network error for {title!r}: {exc}") from exc
            except ValueError as exc:
                raise OMDbClientError(f"Invalid JSON for {title!r}") from exc

            error_message = data.get("Error")

            if error_message in {"Request limit reached!", "Invalid API key!"}:
                if self._switch_to_next_key():
                    continue
                raise OMDbKeyExhaustedError("No working API keys left.")

            if data.get("Response") == "True":
                return data

            if error_message == "Movie not found!":
                raise OMDbNotFoundError(f"Movie not found: {title!r}")

            raise OMDbClientError(
                f"OMDb error for {title!r}: {error_message or 'Unknown error'}"
            )

    def close(self) -> None:
        self.session.close()


def save_outputs(
    results: list[dict[str, Any]],
    failed_titles: list[str],
    df_left: pd.DataFrame,
    success_csv: str,
    failed_csv: str,
    left_csv: str,
) -> None:
    pd.DataFrame(results).to_csv(success_csv, index=False, encoding="utf-8")
    pd.DataFrame({"title": failed_titles}).to_csv(failed_csv, index=False, encoding="utf-8")
    df_left.to_csv(left_csv, index=False, encoding="utf-8")


def process_movies(
    input_csv: str,
    success_csv: str,
    failed_csv: str,
    left_csv: str,
    client: OMDbClient,
    chunk_size: int = 20,
) -> None:
    df = pd.read_csv(input_csv, encoding="utf-8", dtype={"title": "string"})

    results: list[dict[str, Any]] = []
    failed_titles: list[str] = []
    processed_indices: list[int] = []
    last_saved_success_count = 0

    for idx, title in df["title"].items():
        print(f"Processing {idx + 1}/{len(df)}: {title!r}")

        try:
            data = client.fetch_by_title(title)
            results.append(data)
        except OMDbNotFoundError:
            failed_titles.append(title)
        except OMDbKeyExhaustedError:
            print("All API keys are exhausted. Saving progress...")
            df_left = df.drop(index=processed_indices)
            save_outputs(results, failed_titles, df_left, success_csv, failed_csv, left_csv)
            return
        except OMDbClientError as exc:
            print(exc)
            failed_titles.append(title)

        processed_indices.append(idx)

        if len(results) - last_saved_success_count >= chunk_size:
            df_left = df.drop(index=processed_indices)
            save_outputs(results, failed_titles, df_left, success_csv, failed_csv, left_csv)
            last_saved_success_count = len(results)

    df_left = df.drop(index=processed_indices)
    save_outputs(results, failed_titles, df_left, success_csv, failed_csv, left_csv)
    print("Done.")


if __name__ == "__main__":
    client = OMDbClient(timeout=10)

    try:
        process_movies(
            input_csv="dataset/onlyfilms.csv",
            success_csv="dataset/films_success.csv",
            failed_csv="dataset/films_failed.csv",
            left_csv="dataset/films_remaining.csv",
            client=client,
            chunk_size=20,
        )
    finally:
        client.close()

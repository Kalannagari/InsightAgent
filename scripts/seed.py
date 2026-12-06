"""Load the public Olist release through the private Compose administrator socket."""

import csv
import io
import re
import subprocess
import urllib.request
import zipfile
from pathlib import Path

TABLES = (
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
    "customers",
    "products",
    "sellers",
    "geolocation",
    "product_category_translation",
)
ARCHIVE = Path("data/raw/olist.zip")
URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"


def psql(command, data=None):
    subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "db",
            "psql",
            "-X",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "insight",
            "-c",
            command,
        ],
        input=data,
        check=True,
    )


def datatype(column):
    if column.endswith(("_timestamp", "_date", "_limit_date")):
        return "timestamp"
    if column in {"price", "freight_value", "payment_value", "geolocation_lat", "geolocation_lng"}:
        return "numeric"
    if column in {
        "payment_sequential",
        "payment_installments",
        "review_score",
        "order_item_id",
    } or column.startswith(
        (
            "product_length",
            "product_weight",
            "product_height",
            "product_width",
            "product_photos",
            "product_name_leng",
            "product_description_leng",
        )
    ):
        return "integer"
    return "text"


def main():
    if not ARCHIVE.exists():
        ARCHIVE.parent.mkdir(exist_ok=True, parents=True)
        tmp = ARCHIVE.with_suffix(".download")
        urllib.request.urlretrieve(URL, tmp)
        if not zipfile.is_zipfile(tmp):
            raise ValueError("Dataset download was not a ZIP archive")
        tmp.replace(ARCHIVE)
    with zipfile.ZipFile(ARCHIVE) as archive:
        files = {Path(n).name: n for n in archive.namelist()}
        # Build staging tables. One final transaction switches the complete dataset.
        for table in TABLES:
            filename = (
                "product_category_name_translation.csv"
                if table == "product_category_translation"
                else f"olist_{table}_dataset.csv"
            )
            raw = archive.read(files[filename])
            header = next(csv.reader(io.StringIO(raw.splitlines()[0].decode("utf-8-sig"))))
            if not all(re.fullmatch("[a-z][a-z0-9_]*", c) for c in header):
                raise ValueError("Unexpected column name")
            definition = ", ".join(f"{c} {datatype(c)}" for c in header)
            psql(
                f"CREATE SCHEMA IF NOT EXISTS seed_staging; DROP TABLE IF EXISTS seed_staging.{table}; CREATE TABLE seed_staging.{table} ({definition})"
            )
            psql(f"COPY seed_staging.{table} FROM STDIN WITH (FORMAT csv, HEADER true)", raw)
        queries = ["BEGIN"]
        for table in TABLES:
            queries.extend(
                [
                    f"DROP TABLE IF EXISTS shop.{table}",
                    f"ALTER TABLE seed_staging.{table} SET SCHEMA shop",
                    f"GRANT SELECT ON shop.{table} TO app_ro,app_rw",
                ]
            )
        psql("; ".join([*queries, "COMMIT"]))
    print("Loaded all nine shop tables.")


if __name__ == "__main__":
    main()

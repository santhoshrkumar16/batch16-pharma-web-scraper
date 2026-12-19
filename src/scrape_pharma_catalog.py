# ============================================================
# Script Name : scrape_pharma_catalog.py
# Project     : Batch 16 - Python Task 5
# Objective   : Web Scraping & HTML Data Extraction
#               (Life Sciences Commercial Intelligence)
# Created By  : Santhosh Kumar
# Created Date: 19-12-2026
# Modified Date: 19-12-2026
#
# Comments:
# This program extracts pharmaceutical product information
# from multi-page HTML catalog files using BeautifulSoup.
# It performs data cleaning, normalization, missing-value
# handling, CSV export and PostgreSQL database ingestion.
#
# ============================================================
#
# PSEUDOCODE:
#
# Step 1 : Import required Python libraries and define paths.
# Step 2 : Read database and scraping configurations.
# Step 3 : Configure logging to console and log file.
# Step 4 : Connect to PostgreSQL and execute SQL schema.
# Step 5 : Fetch HTML pages using local files or HTTP requests.
# Step 6 : Parse HTML and extract pharmaceutical product data.
# Step 7 : Clean prices, normalize values and handle missing data.
# Step 8 : Create DataFrame, remove duplicates and export CSV.
# Step 9 : Load cleaned records into PostgreSQL transactionally.
# Step 10: Log processing summary and complete execution.
#
# ============================================================


# STEP 1: IMPORT REQUIRED PYTHON LIBRARIES
# ============================================================

import configparser
import logging
import re

from pathlib import Path

import pandas as pd
import requests

from bs4 import BeautifulSoup

from sqlalchemy import create_engine, text, URL


# STEP 2: DEFINE PROJECT PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]

CONFIG_FILE = BASE_DIR / "config" / "settings.ini"


# STEP 3: READ CONFIGURATION FILE
# ============================================================

config = configparser.ConfigParser()

if not CONFIG_FILE.exists():
    raise FileNotFoundError(
        f"Configuration file not found: {CONFIG_FILE}"
    )

config.read(CONFIG_FILE)

# Database configuration

DB_HOST = config.get("database", "host")
DB_PORT = config.getint("database", "port")
DB_NAME = config.get("database", "dbname")
DB_USER = config.get("database", "user")
DB_PASSWORD = config.get("database", "password")

# Scraping configuration

BASE_URL = config.get("scraping", "base_url")

USE_LOCAL_FILES = config.getboolean(
    "scraping", "use_local_files"
)

LOCAL_HTML_DIR = BASE_DIR / config.get(
    "scraping", "local_html_dir"
)

PAGE_FILES = [
    page.strip()
    for page in config.get(
        "scraping", "page_files"
    ).split(",")
    if page.strip()
]

REQUEST_TIMEOUT = config.getint(
    "scraping", "request_timeout_sec"
)

# Output paths

SQL_FILE = BASE_DIR / config.get(
    "paths", "sql_init_file"
)

OUTPUT_CSV = BASE_DIR / config.get(
    "paths", "output_csv"
)

LOG_FILE = BASE_DIR / config.get(
    "paths", "log_file"
)


# STEP 4: CREATE REQUIRED DIRECTORIES
# ============================================================

for directory in [
    OUTPUT_CSV.parent,
    LOG_FILE.parent
]:
    directory.mkdir(
        parents=True,
        exist_ok=True
    )


# STEP 5: CONFIGURE LOGGING
# ============================================================

logger = logging.getLogger("PHARMA_WEB_SCRAPER")

logger.setLevel(logging.INFO)

logger.handlers.clear()

formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(message)s"
)

# Console logging

console_handler = logging.StreamHandler()

console_handler.setFormatter(formatter)

# File logging

file_handler = logging.FileHandler(
    LOG_FILE,
    mode="a",
    encoding="utf-8"
)

file_handler.setFormatter(formatter)

logger.addHandler(console_handler)

logger.addHandler(file_handler)


# STEP 6: CREATE DATABASE CONNECTION
# ============================================================

def connect_database():

    logger.info("STEP_1: Reading configuration file started")

    logger.info(
        "STEP_1 completed successfully."
    )

    logger.info(
        "STEP_2: Connecting to PostgreSQL"
    )

    database_url = URL.create(
        drivername="postgresql+psycopg2",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME
    )

    engine = create_engine(database_url)

    # Test database connection

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    logger.info(
        "STEP_2 connecting to PostgreSQL successfully."
    )

    return engine


# STEP 7: EXECUTE SQL SCHEMA
# ============================================================

def initialize_database(engine):

    logger.info(
        "STEP_3: Executing SQL schema"
    )

    if not SQL_FILE.exists():
        raise FileNotFoundError(
            f"SQL file not found: {SQL_FILE}"
        )

    sql_script = SQL_FILE.read_text(
        encoding="utf-8"
    )

    with engine.begin() as connection:

        connection.exec_driver_sql(
            sql_script
        )

    logger.info(
        "STEP_3 SQL schema executed successfully."
    )


# STEP 8: FETCH HTML PAGES
# ============================================================

def fetch_html(filename):

    logger.info(
        f"Reading HTML page: {filename}"
    )

    if USE_LOCAL_FILES:

        file_path = LOCAL_HTML_DIR / filename

        if not file_path.exists():
            raise FileNotFoundError(
                f"HTML file not found: {file_path}"
            )

        html_content = file_path.read_text(
            encoding="utf-8"
        )

    else:

        url = f"{BASE_URL.rstrip('/')}/{filename}"

        response = requests.get(
            url,
            timeout=REQUEST_TIMEOUT
        )

        response.raise_for_status()

        html_content = response.text

    return html_content


# STEP 9: EXTRACT PHARMACEUTICAL DATA
# ============================================================

def extract_text(card, selector, default=""):

    tag = card.select_one(selector)

    if tag:

        return tag.get_text(
            strip=True
        )

    return default


def parse_html(html_content, filename):

    soup = BeautifulSoup(
        html_content,
        "html.parser"
    )

    drug_cards = soup.select(
        "div.drug-card"
    )

    records = []

    for card in drug_cards:

        # Extract SKU

        sku_code = card.get(
            "data-sku", ""
        ).strip().upper()

        # Extract drug name

        drug_name = extract_text(
            card, "h2.drug-name"
        )

        # Extract therapeutic area

        therapeutic_area = extract_text(
            card, "span.therapeutic-area"
        )

        # Extract dosage form

        dosage_form = extract_text(
            card, "span.dosage-form"
        )

        # Extract and clean price

        raw_price = extract_text(
            card, "span.unit-price"
        )

        clean_price = re.sub(
            r"[^0-9.]",
            "",
            raw_price
        )

        unit_price = round(
            float(clean_price),
            2
        )

        # Identify cold-chain requirement

        storage_tag = extract_text(
            card, "span.storage-tag"
        )

        requires_cold_chain = (
            "cold-chain" in storage_tag.lower()
        )

        # Extract stock status

        stock_status = extract_text(
            card, "span.stock-status"
        ).upper()

        # Handle missing manufacturer

        manufacturer = extract_text(
            card,
            "span.manufacturer",
            default="UNKNOWN"
        )

        # Source HTML page

        source_page = filename

        record = {

            "sku_code": sku_code,

            "drug_name": drug_name,

            "therapeutic_area": therapeutic_area,

            "dosage_form": dosage_form,

            "unit_price_usd": unit_price,

            "requires_cold_chain": requires_cold_chain,

            "stock_status": stock_status,

            "manufacturer": manufacturer,

            "source_page": source_page

        }

        records.append(record)

    logger.info(
        f"Extracted {len(records)} drug records from {filename}"
    )

    return records


# STEP 10: CLEAN DATA AND EXPORT CSV
# ============================================================

def clean_and_export(records):

    logger.info(
        "STEP_4: Cleaning and normalizing extracted data"
    )

    df = pd.DataFrame(records)

    if df.empty:
        raise ValueError(
            "No pharmaceutical records were extracted."
        )

    # Remove records without mandatory identifiers

    df = df[
        df["sku_code"].str.strip() != ""
    ].copy()

    # Remove duplicate SKU records

    df = df.drop_duplicates(
        subset=["sku_code"],
        keep="first"
    )

    # Ensure correct price format

    df["unit_price_usd"] = df[
        "unit_price_usd"
    ].round(2)

    # Ensure correct Boolean format

    df["requires_cold_chain"] = df[
        "requires_cold_chain"
    ].astype(bool)

    # Export CSV

    df.to_csv(
        OUTPUT_CSV,
        index=False
    )

    logger.info(
        "STEP_4 cleaning and CSV export completed successfully."
    )

    logger.info(
        f"CSV backup created: {OUTPUT_CSV}"
    )

    return df


# STEP 11: LOAD DATA INTO POSTGRESQL
# ============================================================

def load_to_database(engine, df):

    logger.info(
        "STEP_5: Loading records into PostgreSQL"
    )

    with engine.begin() as connection:

        # Remove previous records to ensure idempotency

        connection.execute(
            text(
                "TRUNCATE TABLE stg_scraped_drug_catalog"
            )
        )

        # Insert cleaned records

        df.to_sql(
            "stg_scraped_drug_catalog",
            con=connection,
            if_exists="append",
            index=False
        )

    logger.info(
        "STEP_5 PostgreSQL data loading completed successfully."
    )


# STEP 12: MAIN EXECUTION
# ============================================================

def main():

    start_time = pd.Timestamp.now()

    logger.info(
        "=================================================="
    )

    logger.info(
        "scrape_pharma_catalog.py started"
    )

    try:

        # Connect to database

        engine = connect_database()

        # Execute SQL schema

        initialize_database(engine)

        all_records = []

        parsed_pages = 0

        # Process multiple HTML pages

        for filename in PAGE_FILES:

            try:

                html_content = fetch_html(
                    filename
                )

                records = parse_html(
                    html_content,
                    filename
                )

                all_records.extend(records)

                parsed_pages += 1

            except (
                FileNotFoundError,
                requests.RequestException
            ) as error:

                logger.error(
                    f"Failed to process {filename}: {error}"
                )

                raise

        # Clean and export data

        df = clean_and_export(
            all_records
        )

        # Load into PostgreSQL

        load_to_database(
            engine,
            df
        )

        # Calculate summary

        total_records = len(df)

        cold_chain_count = int(
            df["requires_cold_chain"].sum()
        )

        ambient_count = (
            total_records - cold_chain_count
        )

        # Log processing summary

        logger.info(
            "========== PROCESSING SUMMARY =========="
        )

        logger.info(
            f"HTML files parsed: {parsed_pages}"
        )

        logger.info(
            f"Total drug catalog records loaded: {total_records}"
        )

        logger.info(
            f"Cold-chain items: {cold_chain_count}"
        )

        logger.info(
            f"Ambient items: {ambient_count}"
        )

        logger.info(
            f"CSV backup: {OUTPUT_CSV}"
        )

        logger.info(
            "Database loading completed successfully."
        )

        logger.info(
            "scrape_pharma_catalog.py completed successfully."
        )

    except Exception:

        logger.exception(
            "ERROR: Pharmaceutical web scraping process failed."
        )

        raise

    finally:

        if "engine" in locals():

            engine.dispose()

        end_time = pd.Timestamp.now()

        logger.info(
            f"Execution completed at {end_time}"
        )


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()


# ============================================================
# END OF PROGRAM
# ============================================================
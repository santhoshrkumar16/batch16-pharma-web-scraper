# Batch 16 - Pharmaceutical Web Scraper

## Project Information

Project: Web Scraping and HTML Data Extraction
Domain: Life Sciences Commercial Intelligence
Created By: Santhosh Kumar

## Objective

Extract pharmaceutical product information from HTML
catalog pages using Python BeautifulSoup.

Clean and normalize the extracted information,
export the records to CSV, and load them into PostgreSQL.

## Technologies

- Python 3.10+
- BeautifulSoup
- Requests
- Pandas
- SQLAlchemy
- PostgreSQL
- Git and GitHub

## Input Files

- page_1.html
- page_2.html

## Output

- scraped_drug_catalog.csv
- PostgreSQL table: stg_scraped_drug_catalog
- web_scraper.log

## Execution

Run from the project root:

python src/scrape_pharma_catalog.py

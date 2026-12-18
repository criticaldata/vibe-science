"""
PubMed Scraper using NCBI E-utilities API
Extracts paper information from PubMed and saves to CSV
Fetches full titles, abstracts, authors, and publication years
"""

import csv
import time
import requests
import xml.etree.ElementTree as ET
from typing import List, Dict, Optional
import pandas as pd
from urllib.parse import quote_plus


# PubMed search query
PUBMED_QUERY = (
    '("large language model*" OR "generative AI" OR "ChatGPT") '
    'AND ("research integrity" OR "reproducibility" OR "peer review" OR "scientific misconduct") '
    'AND ("biomedical" OR "health" OR "clinical research") '
    'AND (2023:2025[pdat])'
)

# Pre-encoded PubMed URL for reference
PUBMED_URL = (
    "https://pubmed.ncbi.nlm.nih.gov/?term="
    "%28%22large+language+model*%22+OR+%22generative+AI%22+OR+%22ChatGPT%22%29"
    "+AND+%28%22research+integrity%22+OR+%22reproducibility%22+OR+%22peer+review%22"
    "+OR+%22scientific+misconduct%22%29+AND+%28%22biomedical%22+OR+%22health%22"
    "+OR+%22clinical+research%22%29+AND+%282023%3A2025%5Bpdat%5D%29"
)

# Expected number of results
EXPECTED_RESULTS = 624

# NCBI E-utilities base URLs
ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def search_pubmed(query: str, retmax: int = 10000) -> List[str]:
    """
    Search PubMed using E-utilities and return list of PMIDs.

    Args:
        query: PubMed search query
        retmax: Maximum number of results to retrieve

    Returns:
        List of PubMed IDs (PMIDs)
    """
    print(f"Searching PubMed for query...")
    print(f"Query: {query[:100]}...")

    params = {
        "db": "pubmed",
        "term": query,
        "retmax": retmax,
        "retmode": "xml",
        "usehistory": "y"
    }

    try:
        response = requests.get(ESEARCH_URL, params=params, timeout=60)
        response.raise_for_status()

        # Parse XML response
        root = ET.fromstring(response.content)

        # Get total count
        count_elem = root.find("Count")
        total_count = int(count_elem.text) if count_elem is not None else 0
        print(f"Total results found: {total_count}")

        # Get PMIDs
        pmids = []
        id_list = root.find("IdList")
        if id_list is not None:
            for id_elem in id_list.findall("Id"):
                if id_elem.text:
                    pmids.append(id_elem.text)

        print(f"Retrieved {len(pmids)} PMIDs")
        return pmids

    except requests.RequestException as e:
        print(f"Error searching PubMed: {e}")
        return []


def fetch_article_details(pmids: List[str], batch_size: int = 100) -> List[Dict]:
    """
    Fetch detailed article information for a list of PMIDs.

    Args:
        pmids: List of PubMed IDs
        batch_size: Number of articles to fetch per request

    Returns:
        List of dictionaries containing article information
    """
    articles = []
    total_pmids = len(pmids)

    print(f"\nFetching article details for {total_pmids} articles...")

    # Process in batches to avoid overwhelming the API
    for i in range(0, total_pmids, batch_size):
        batch_pmids = pmids[i:i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (total_pmids + batch_size - 1) // batch_size

        print(f"Processing batch {batch_num}/{total_batches} ({len(batch_pmids)} articles)...")

        params = {
            "db": "pubmed",
            "id": ",".join(batch_pmids),
            "retmode": "xml",
            "rettype": "abstract"
        }

        try:
            response = requests.get(EFETCH_URL, params=params, timeout=120)
            response.raise_for_status()

            # Parse XML response
            root = ET.fromstring(response.content)

            # Process each article
            for article_elem in root.findall(".//PubmedArticle"):
                article_info = parse_pubmed_article(article_elem)
                if article_info:
                    articles.append(article_info)

            # Rate limiting - be respectful to NCBI servers
            if i + batch_size < total_pmids:
                time.sleep(0.5)  # 500ms between requests

        except requests.RequestException as e:
            print(f"  Error fetching batch {batch_num}: {e}")
            continue
        except ET.ParseError as e:
            print(f"  Error parsing XML for batch {batch_num}: {e}")
            continue

    print(f"\nSuccessfully fetched {len(articles)} articles")
    return articles


def parse_pubmed_article(article_elem) -> Optional[Dict]:
    """
    Parse a PubmedArticle XML element and extract relevant information.

    Args:
        article_elem: XML element containing article data

    Returns:
        Dictionary with article information or None if parsing fails
    """
    try:
        medline_citation = article_elem.find("MedlineCitation")
        if medline_citation is None:
            return None

        article = medline_citation.find("Article")
        if article is None:
            return None

        # Extract PMID
        pmid_elem = medline_citation.find("PMID")
        pmid = pmid_elem.text if pmid_elem is not None else "N/A"

        # Extract title (get FULL title)
        title = "N/A"
        article_title = article.find("ArticleTitle")
        if article_title is not None:
            # Get all text content including nested elements
            title = get_element_text(article_title)

        # Extract abstract (get FULL abstract)
        abstract = "N/A"
        abstract_elem = article.find("Abstract")
        if abstract_elem is not None:
            abstract_texts = []
            for abstract_text in abstract_elem.findall("AbstractText"):
                label = abstract_text.get("Label", "")
                text = get_element_text(abstract_text)
                if text:
                    if label:
                        abstract_texts.append(f"{label}: {text}")
                    else:
                        abstract_texts.append(text)
            if abstract_texts:
                abstract = " ".join(abstract_texts)

        # Extract authors (get ALL author names)
        authors = []
        author_list = article.find("AuthorList")
        if author_list is not None:
            for author in author_list.findall("Author"):
                last_name = author.find("LastName")
                fore_name = author.find("ForeName")
                collective_name = author.find("CollectiveName")

                if last_name is not None and fore_name is not None:
                    authors.append(f"{fore_name.text} {last_name.text}")
                elif last_name is not None:
                    authors.append(last_name.text)
                elif collective_name is not None:
                    authors.append(collective_name.text)

        authors_str = "; ".join(authors) if authors else "N/A"

        # Extract publication year
        year = "N/A"

        # Try ArticleDate first (electronic publication date)
        article_date = article.find("ArticleDate")
        if article_date is not None:
            year_elem = article_date.find("Year")
            if year_elem is not None:
                year = year_elem.text

        # If no ArticleDate, try PubDate
        if year == "N/A":
            journal = article.find("Journal")
            if journal is not None:
                journal_issue = journal.find("JournalIssue")
                if journal_issue is not None:
                    pub_date = journal_issue.find("PubDate")
                    if pub_date is not None:
                        year_elem = pub_date.find("Year")
                        if year_elem is not None:
                            year = year_elem.text
                        else:
                            # Sometimes year is in MedlineDate
                            medline_date = pub_date.find("MedlineDate")
                            if medline_date is not None and medline_date.text:
                                # Extract year from MedlineDate (e.g., "2023 Jan-Feb")
                                import re
                                year_match = re.search(r'\b(20\d{2})\b', medline_date.text)
                                if year_match:
                                    year = year_match.group(1)

        # Extract journal name
        journal_name = "N/A"
        journal = article.find("Journal")
        if journal is not None:
            journal_title = journal.find("Title")
            if journal_title is not None and journal_title.text:
                journal_name = journal_title.text
            else:
                # Try ISOAbbreviation as fallback
                iso_abbrev = journal.find("ISOAbbreviation")
                if iso_abbrev is not None and iso_abbrev.text:
                    journal_name = iso_abbrev.text

        # Construct PubMed URL
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid != "N/A" else "N/A"

        return {
            "pmid": pmid,
            "title": title.strip() if title else "N/A",
            "authors": authors_str,
            "year": year,
            "journal": journal_name,
            "abstract": abstract.strip() if abstract else "N/A",
            "url": url
        }

    except Exception as e:
        print(f"  Error parsing article: {e}")
        return None


def get_element_text(element) -> str:
    """
    Get all text content from an XML element, including nested elements.
    Handles elements with mixed content (text + child elements).

    Args:
        element: XML element

    Returns:
        Full text content as string
    """
    if element is None:
        return ""

    # Use itertext to get all text including from child elements
    text_parts = []
    for text in element.itertext():
        if text:
            text_parts.append(text.strip())

    return " ".join(text_parts)


def save_to_csv(articles: List[Dict], filename: str = "pubmed_results.csv"):
    """
    Save articles to CSV file.

    Args:
        articles: List of article dictionaries
        filename: Output CSV filename
    """
    if not articles:
        print("No articles to save!")
        return

    # Create DataFrame
    df = pd.DataFrame(articles)

    # Reorder columns
    column_order = ["pmid", "title", "authors", "year", "journal", "abstract", "url"]
    df = df[[col for col in column_order if col in df.columns]]

    # Save to CSV
    df.to_csv(filename, index=False, encoding="utf-8", quoting=csv.QUOTE_ALL)
    print(f"\nResults saved to: {filename}")
    print(f"Total articles saved: {len(articles)}")

    return df


def verify_results(articles: List[Dict], expected_count: int = EXPECTED_RESULTS) -> bool:
    """
    Verify that the expected number of results were retrieved.

    Args:
        articles: List of article dictionaries
        expected_count: Expected number of results

    Returns:
        True if count matches, False otherwise
    """
    actual_count = len(articles)

    print("\n" + "=" * 70)
    print("VERIFICATION TEST")
    print("=" * 70)
    print(f"Expected results: {expected_count}")
    print(f"Actual results:   {actual_count}")

    if actual_count == expected_count:
        print(f"✓ TEST PASSED: Retrieved exactly {expected_count} articles")
        return True
    elif actual_count > expected_count:
        print(f"⚠ TEST NOTICE: Retrieved {actual_count - expected_count} MORE articles than expected")
        print("  (This may indicate new publications since the expected count was set)")
        return True  # More results is generally acceptable
    else:
        print(f"✗ TEST FAILED: Missing {expected_count - actual_count} articles")
        return False


def print_sample_articles(articles: List[Dict], num_samples: int = 3):
    """
    Print sample articles to verify data quality.

    Args:
        articles: List of article dictionaries
        num_samples: Number of samples to print
    """
    print("\n" + "=" * 70)
    print("SAMPLE ARTICLES (verifying data extraction)")
    print("=" * 70)

    for i, article in enumerate(articles[:num_samples], 1):
        print(f"\n--- Article {i} ---")
        print(f"PMID: {article.get('pmid', 'N/A')}")
        print(f"Title: {article.get('title', 'N/A')[:150]}...")
        print(f"Authors: {article.get('authors', 'N/A')[:100]}...")
        print(f"Year: {article.get('year', 'N/A')}")
        print(f"Journal: {article.get('journal', 'N/A')}")
        abstract = article.get('abstract', 'N/A')
        print(f"Abstract ({len(abstract)} chars): {abstract[:200]}...")
        print(f"URL: {article.get('url', 'N/A')}")


def run_data_quality_checks(articles: List[Dict]) -> Dict:
    """
    Run data quality checks on the extracted articles.

    Args:
        articles: List of article dictionaries

    Returns:
        Dictionary with quality metrics
    """
    print("\n" + "=" * 70)
    print("DATA QUALITY CHECKS")
    print("=" * 70)

    total = len(articles)
    if total == 0:
        print("No articles to check!")
        return {}

    # Count articles with valid data
    with_title = sum(1 for a in articles if a.get("title") and a.get("title") != "N/A")
    with_abstract = sum(1 for a in articles if a.get("abstract") and a.get("abstract") != "N/A")
    with_authors = sum(1 for a in articles if a.get("authors") and a.get("authors") != "N/A")
    with_year = sum(1 for a in articles if a.get("year") and a.get("year") != "N/A")

    # Calculate percentages
    title_pct = (with_title / total) * 100
    abstract_pct = (with_abstract / total) * 100
    authors_pct = (with_authors / total) * 100
    year_pct = (with_year / total) * 100

    print(f"Articles with title:    {with_title}/{total} ({title_pct:.1f}%)")
    print(f"Articles with abstract: {with_abstract}/{total} ({abstract_pct:.1f}%)")
    print(f"Articles with authors:  {with_authors}/{total} ({authors_pct:.1f}%)")
    print(f"Articles with year:     {with_year}/{total} ({year_pct:.1f}%)")

    # Check year distribution
    year_counts = {}
    for article in articles:
        year = article.get("year", "Unknown")
        year_counts[year] = year_counts.get(year, 0) + 1

    print("\nYear distribution:")
    for year in sorted(year_counts.keys()):
        print(f"  {year}: {year_counts[year]} articles")

    # Abstract length statistics
    abstract_lengths = [len(a.get("abstract", "")) for a in articles if a.get("abstract") and a.get("abstract") != "N/A"]
    if abstract_lengths:
        avg_length = sum(abstract_lengths) / len(abstract_lengths)
        min_length = min(abstract_lengths)
        max_length = max(abstract_lengths)
        print(f"\nAbstract length statistics:")
        print(f"  Average: {avg_length:.0f} characters")
        print(f"  Min: {min_length} characters")
        print(f"  Max: {max_length} characters")

    return {
        "total": total,
        "with_title": with_title,
        "with_abstract": with_abstract,
        "with_authors": with_authors,
        "with_year": with_year,
        "year_distribution": year_counts
    }


def main():
    """Main function to run the PubMed scraper."""
    print("=" * 70)
    print("PubMed Article Scraper (NCBI E-utilities API)")
    print("=" * 70)
    print(f"\nQuery: {PUBMED_QUERY}")
    print(f"\nPubMed URL: {PUBMED_URL}")
    print(f"\nExpected results: {EXPECTED_RESULTS}")
    print("\n" + "-" * 70)

    # Step 1: Search PubMed and get PMIDs
    pmids = search_pubmed(PUBMED_QUERY, retmax=10000)

    if not pmids:
        print("\nNo results found. Please check the query.")
        return

    # Step 2: Fetch article details
    articles = fetch_article_details(pmids, batch_size=100)

    if not articles:
        print("\nFailed to fetch article details.")
        return

    # Step 3: Print sample articles
    print_sample_articles(articles, num_samples=3)

    # Step 4: Run data quality checks
    run_data_quality_checks(articles)

    # Step 5: Verify expected count
    test_passed = verify_results(articles, EXPECTED_RESULTS)

    # Step 6: Save to CSV
    output_file = "pubmed_llm_research_integrity_results.csv"
    df = save_to_csv(articles, output_file)

    # Final summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Total articles extracted: {len(articles)}")
    print(f"Output file: {output_file}")
    print(f"Verification test: {'PASSED' if test_passed else 'FAILED'}")
    print("=" * 70)

    return articles


if __name__ == "__main__":
    articles = main()

"""
PubMed Article Filtering Script
Applies inclusion/exclusion criteria to filter articles for manual review
Target: Filter ~624 papers down to 30-50 for manual review
"""

import pandas as pd
import re
from typing import List, Tuple
import os


# =============================================================================
# INCLUSION KEYWORDS - HIGH PRIORITY (strong signals for research integrity)
# =============================================================================
INCLUDE_KEYWORDS_HIGH = [
    "hallucination",
    "misinformation",
    "fabricat",      # matches fabricate, fabrication, fabricated
    "integrity",
    "misconduct",
    "retraction",
    "peer review",
    "authorship",
    "plagiarism",
    "reproducibility",
    "replicat",      # matches replicate, replication, replicability
    # Added based on bibliography paper analysis
    "research integrity",
    "open science",
    "disclosure",
    "reporting guideline",
]

# =============================================================================
# INCLUSION KEYWORDS - STANDARD
# =============================================================================
INCLUDE_KEYWORDS_STANDARD = [
    "error",
    "accuracy",
    "reliability",
    "ethic",         # matches ethics, ethical
    "bias",
    "transparency",
    "accountability",
    "trustworth",    # matches trustworthy, trustworthiness
    "misleading",
    "false",
    "incorrect",
    # Added based on bibliography paper analysis
    "guideline",     # matches guideline, guidelines
    "standard",      # matches standard, standards
    "recommend",     # matches recommend, recommendation, recommendations
    "rigor",         # matches rigor, rigorous
    "quality",
    "valid",         # matches valid, validity, validation
]

# Combined for backward compatibility
INCLUDE_KEYWORDS = INCLUDE_KEYWORDS_HIGH + INCLUDE_KEYWORDS_STANDARD

# Minimum thresholds
MIN_INCLUDE_KEYWORDS = 5       # Must have at least 5 include keywords total
MIN_HIGH_PRIORITY_KEYWORDS = 2  # Must have at least 2 high-priority keywords

# =============================================================================
# EXCLUSION KEYWORDS (exclude if primary focus)
# =============================================================================
EXCLUDE_KEYWORDS = [
    # Medical exam/benchmarking focus
    "exam performance",
    "board exam",
    "usmle",
    "licensing",
    "student assessment",
    # Clinical diagnosis focus (not research integrity)
    "diagnosis accuracy",
    "diagnostic performance",
    "image classification",
    "radiology ai",
    "pathology ai",
    "treatment recommendation",
    "drug discovery",
    "clinical decision support",
    # Benchmarking/comparison focus
    "chatbot comparison",
    "benchmark test"
]

# Additional exclusion patterns for article types
EXCLUDE_ARTICLE_TYPES = [
    "conference abstract",
    "letter to the editor",
    "editorial",
    "erratum",
    "corrigendum"
]

# =============================================================================
# BIBLIOGRAPHY PAPERS - Reference PMIDs (for tracking, not force-including)
# These are papers from the user's existing bibliography
# =============================================================================
BIBLIOGRAPHY_PMIDS = [
    40520798,  # Medical large language models are vulnerable to data-poisoning attacks
    41159127,  # Automated fact-checking of climate claims with large language models
    39838160,  # Generalization bias in large language model summarization
    38239338,  # Disclosure standards for social media and generative AI research
    41269747,  # Quantifying large language model usage in scientific papers
    40824599,  # How Deep Do Large Language Models Internalize Scientific Literature
    41013533,  # From chaos to symbiosis: adaptive co-evolution strategies for GenAI
    40653157,  # ELEVATE-GenAI: reporting guidelines for LLMs in health economics
    40124128,  # Open Science at the generative AI turn
]


def load_articles(filepath: str) -> pd.DataFrame:
    """
    Load articles from CSV file.

    Args:
        filepath: Path to the CSV file

    Returns:
        DataFrame with articles
    """
    print(f"Loading articles from: {filepath}")
    df = pd.read_csv(filepath)
    print(f"Loaded {len(df)} articles")
    return df


def count_include_keywords(text: str) -> Tuple[int, int, List[str], List[str]]:
    """
    Count how many inclusion keywords appear in the text.

    Args:
        text: Text to search (title + abstract)

    Returns:
        Tuple of (total_count, high_priority_count, matched_high, matched_standard)
    """
    if not isinstance(text, str):
        return 0, 0, [], []

    text_lower = text.lower()
    matched_high = []
    matched_standard = []

    # Check high priority keywords (use prefix match to catch plurals/variations)
    for keyword in INCLUDE_KEYWORDS_HIGH:
        # Use prefix match: \bkeyword matches keyword, keywords, etc.
        pattern = r'\b' + re.escape(keyword)
        if re.search(pattern, text_lower):
            matched_high.append(keyword)

    # Check standard keywords (use prefix match to catch plurals/variations)
    for keyword in INCLUDE_KEYWORDS_STANDARD:
        pattern = r'\b' + re.escape(keyword)
        if re.search(pattern, text_lower):
            matched_standard.append(keyword)

    total_count = len(matched_high) + len(matched_standard)
    high_count = len(matched_high)

    return total_count, high_count, matched_high, matched_standard


def check_exclude_keywords(text: str) -> Tuple[bool, List[str]]:
    """
    Check if text has exclusion keywords as primary focus.

    Args:
        text: Text to search (title + abstract)

    Returns:
        Tuple of (should_exclude, list of matched exclude keywords)
    """
    if not isinstance(text, str):
        return False, []

    text_lower = text.lower()
    matched = []

    for keyword in EXCLUDE_KEYWORDS:
        if keyword.lower() in text_lower:
            matched.append(keyword)

    # Exclude if 2+ exclusion keywords found (indicates primary focus)
    # OR if a very strong exclusion signal is in the title
    return len(matched) >= 2, matched


def check_exclude_article_type(title: str, abstract: str) -> Tuple[bool, str]:
    """
    Check if article is an excluded type (editorial, letter, etc.)

    Args:
        title: Article title
        abstract: Article abstract

    Returns:
        Tuple of (should_exclude, reason)
    """
    if not isinstance(title, str):
        title = ""
    if not isinstance(abstract, str):
        abstract = ""

    combined = (title + " " + abstract).lower()

    for article_type in EXCLUDE_ARTICLE_TYPES:
        if article_type in combined:
            return True, f"Article type: {article_type}"

    # Check abstract length (exclude if very short - likely conference abstract)
    if len(abstract) < 500 and abstract != "N/A":
        return True, "Abstract too short (<500 chars)"

    return False, ""


def is_non_english(title: str, abstract: str) -> bool:
    """
    Simple heuristic to detect non-English articles.

    Args:
        title: Article title
        abstract: Article abstract

    Returns:
        True if likely non-English
    """
    if not isinstance(title, str):
        title = ""
    if not isinstance(abstract, str):
        abstract = ""

    combined = title + " " + abstract

    # Check for common non-English indicators
    non_english_indicators = [
        "[article in ",  # PubMed notation for non-English
        "artikkel in",
        "artikel in"
    ]

    for indicator in non_english_indicators:
        if indicator in combined.lower():
            return True

    return False


def is_positive_only(text: str) -> bool:
    """
    Check if article is only positive/promotional about AI without discussing risks.

    Args:
        text: Combined title and abstract

    Returns:
        True if article appears to be only promotional
    """
    if not isinstance(text, str):
        return False

    text_lower = text.lower()

    # Promotional/positive indicators
    positive_only = [
        "revolutioniz",
        "transform healthcare",
        "promising results",
        "great potential",
        "excellent performance",
        "superior performance",
        "outperform"
    ]

    # Risk/concern indicators (if present, not positive-only)
    risk_indicators = [
        "risk", "concern", "limitation", "challenge", "error",
        "hallucination", "bias", "ethics", "caution", "careful",
        "problem", "issue", "danger", "threat", "mislead"
    ]

    has_positive = any(p in text_lower for p in positive_only)
    has_risk = any(r in text_lower for r in risk_indicators)

    # Only exclude if positive language present AND no risk discussion
    return has_positive and not has_risk


def is_technical_algorithm_only(text: str) -> bool:
    """
    Check if article is purely technical algorithm development without integrity focus.

    Args:
        text: Combined title and abstract

    Returns:
        True if article is purely technical
    """
    if not isinstance(text, str):
        return False

    text_lower = text.lower()

    # Technical algorithm indicators
    tech_indicators = [
        "neural network architecture",
        "model training",
        "fine-tuning",
        "hyperparameter",
        "loss function",
        "gradient descent",
        "transformer architecture",
        "attention mechanism",
        "tokenization"
    ]

    # Integrity-related terms (if present, not purely technical)
    integrity_terms = [
        "integrity", "ethics", "bias", "fairness", "transparency",
        "accountability", "reproducibility", "trust", "reliability"
    ]

    has_tech = sum(1 for t in tech_indicators if t in text_lower) >= 2
    has_integrity = any(i in text_lower for i in integrity_terms)

    return has_tech and not has_integrity


def is_guideline_development(text: str) -> bool:
    """
    Check if article primarily develops/proposes new guidelines rather than analyzing AI threats.

    Args:
        text: Combined title and abstract

    Returns:
        True if article is primarily about developing guidelines/checklists
    """
    if not isinstance(text, str):
        return False

    text_lower = text.lower()

    development_indicators = [
        "we present",
        "we developed",
        "we propose",
        "provides a comprehensive checklist",
        "reporting guideline for",
        "extension of the tripod",
        "checklist of",
        "main items and",
        "subitems"
    ]

    threat_indicators = [
        "threat", "risk", "danger", "harm", "problem", "crisis",
        "fabricat", "hallucination", "misinformation", "misconduct",
        "retraction", "plagiarism", "papermill"
    ]

    has_development = sum(1 for d in development_indicators if d in text_lower) >= 2
    has_threat = any(t in text_lower for t in threat_indicators)

    return has_development and not has_threat


def filter_articles(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply all inclusion/exclusion criteria to filter articles.

    Args:
        df: DataFrame with all articles

    Returns:
        Filtered DataFrame
    """
    print("\n" + "=" * 70)
    print("APPLYING FILTERS")
    print("=" * 70)

    results = []

    for _, row in df.iterrows():
        title = str(row.get('title', ''))
        abstract = str(row.get('abstract', ''))
        combined_text = title + " " + abstract
        pmid = row.get('pmid')

        # Initialize filter results
        include = True
        exclude_reasons = []

        # Check if this is a bibliography paper (for tracking only)
        is_bibliography_paper = False
        try:
            if int(pmid) in BIBLIOGRAPHY_PMIDS:
                is_bibliography_paper = True
        except (ValueError, TypeError):
            pass

        # === INCLUSION CRITERIA ===
        total_count, high_count, matched_high, matched_standard = count_include_keywords(combined_text)
        include_matched = matched_high + matched_standard

        # Weighted score: total + high - high-priority keywords get bonus weight
        # This rewards papers with more research integrity focus
        weighted_score = total_count + high_count  # high_count adds bonus on top of total

        # Pass if: (score >= 8) OR (score >= 7 AND total >= 7)
        passes_threshold = (weighted_score >= 8) or (weighted_score >= 7 and total_count >= 7)

        if not passes_threshold or high_count < 1:
            include = False
            exclude_reasons.append(f"Score {weighted_score}, total={total_count}, high={high_count}")

        # === EXCLUSION CRITERIA ===
        # 1. Check for exclusion keywords (primary focus)
        should_exclude, exclude_matched = check_exclude_keywords(combined_text)
        if should_exclude:
            include = False
            exclude_reasons.append(f"Exclusion keywords: {', '.join(exclude_matched[:3])}")

        # 2. Check article type
        is_excluded_type, type_reason = check_exclude_article_type(title, abstract)
        if is_excluded_type:
            include = False
            exclude_reasons.append(type_reason)

        # 3. Check for non-English
        if is_non_english(title, abstract):
            include = False
            exclude_reasons.append("Non-English")

        # 4. Check if positive-only (no risk discussion)
        if is_positive_only(combined_text):
            include = False
            exclude_reasons.append("Positive/promotional only")

        # 5. Check if purely technical algorithm paper
        if is_technical_algorithm_only(combined_text):
            include = False
            exclude_reasons.append("Technical algorithm only")

        # 6. Check if guideline development paper
        if is_guideline_development(combined_text):
            include = False
            exclude_reasons.append("Guideline development paper")

        # Determine final include reason
        if include:
            include_reason = "INCLUDED"
        else:
            include_reason = '; '.join(exclude_reasons)

        # Store results
        results.append({
            'pmid': pmid,
            'title': title,
            'authors': row.get('authors'),
            'year': row.get('year'),
            'journal': row.get('journal'),
            'abstract': abstract,
            'url': row.get('url'),
            'included': include,
            'is_bibliography': is_bibliography_paper,
            'include_keyword_count': total_count,
            'include_keywords_matched': ', '.join(include_matched),
            'exclude_reasons': include_reason
        })

    results_df = pd.DataFrame(results)

    # Print summary
    included_count = results_df['included'].sum()
    excluded_count = len(results_df) - included_count

    # Count bibliography papers that passed
    bib_included = results_df[(results_df['is_bibliography']) & (results_df['included'])].shape[0]
    bib_total = results_df['is_bibliography'].sum()
    non_bib_included = included_count - bib_included

    print(f"\nTotal articles: {len(results_df)}")
    print(f"Included: {included_count}")
    print(f"  - Bibliography papers included: {bib_included}/{bib_total}")
    print(f"  - Other papers included: {non_bib_included}")
    print(f"Excluded: {excluded_count}")

    return results_df


def print_exclusion_summary(df: pd.DataFrame):
    """
    Print summary of exclusion reasons.

    Args:
        df: DataFrame with filter results
    """
    print("\n" + "=" * 70)
    print("EXCLUSION REASONS SUMMARY")
    print("=" * 70)

    excluded = df[~df['included']]

    # Count exclusion reasons
    reason_counts = {}
    for reasons in excluded['exclude_reasons']:
        for reason in str(reasons).split('; '):
            # Simplify reason for counting
            if 'include keywords' in reason.lower():
                key = '<2 include keywords'
            elif 'exclusion keywords' in reason.lower():
                key = 'Exclusion keywords (benchmarking/clinical focus)'
            elif 'abstract too short' in reason.lower():
                key = 'Abstract too short'
            elif 'article type' in reason.lower():
                key = 'Excluded article type'
            elif 'non-english' in reason.lower():
                key = 'Non-English'
            elif 'positive' in reason.lower():
                key = 'Positive/promotional only'
            elif 'technical' in reason.lower():
                key = 'Technical algorithm only'
            elif 'guideline development' in reason.lower():
                key = 'Guideline development paper'
            else:
                key = reason

            reason_counts[key] = reason_counts.get(key, 0) + 1

    for reason, count in sorted(reason_counts.items(), key=lambda x: -x[1]):
        print(f"  {reason}: {count}")


def print_sample_included(df: pd.DataFrame, num_samples: int = 5):
    """
    Print sample of included articles.

    Args:
        df: DataFrame with filter results
        num_samples: Number of samples to print
    """
    print("\n" + "=" * 70)
    print(f"SAMPLE INCLUDED ARTICLES (first {num_samples})")
    print("=" * 70)

    included = df[df['included']]

    for i, (_, row) in enumerate(included.head(num_samples).iterrows(), 1):
        print(f"\n--- Article {i} ---")
        print(f"PMID: {row['pmid']}")
        print(f"Title: {row['title'][:120]}...")
        print(f"Year: {row['year']}")
        print(f"Include keywords ({row['include_keyword_count']}): {row['include_keywords_matched']}")


def save_results(df: pd.DataFrame, output_dir: str):
    """
    Save filtered results to CSV files.

    Args:
        df: DataFrame with filter results
        output_dir: Directory to save files
    """
    os.makedirs(output_dir, exist_ok=True)

    # Save included articles (for manual review)
    included = df[df['included']]
    included_file = os.path.join(output_dir, "articles_for_review.csv")
    included.to_csv(included_file, index=False)
    print(f"\nIncluded articles saved to: {included_file}")
    print(f"Articles for manual review: {len(included)}")

    # Save excluded articles (for reference)
    excluded = df[~df['included']]
    excluded_file = os.path.join(output_dir, "articles_excluded.csv")
    excluded.to_csv(excluded_file, index=False)
    print(f"Excluded articles saved to: {excluded_file}")

    # Save full results with all filter info
    full_file = os.path.join(output_dir, "filtering_results_full.csv")
    df.to_csv(full_file, index=False)
    print(f"Full results saved to: {full_file}")


def main():
    """Main function to run the filtering process."""
    print("=" * 70)
    print("PubMed Article Filtering")
    print("Inclusion/Exclusion Criteria Application")
    print("=" * 70)

    # Define paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(script_dir)

    # Try multiple possible locations for the input file
    possible_input_paths = [
        os.path.join(parent_dir, "part-1-apply-criteria", "pubmed_llm_research_integrity_results.csv"),
        os.path.join(parent_dir, "part-1-get-data", "pubmed_llm_research_integrity_results.csv"),
        os.path.join(script_dir, "pubmed_llm_research_integrity_results.csv"),
    ]

    input_file = None
    for path in possible_input_paths:
        if os.path.exists(path):
            input_file = path
            break

    output_dir = script_dir  # Output to same directory as this script

    # Check if input file exists
    if input_file is None:
        print(f"\nError: Input file not found in any of these locations:")
        for path in possible_input_paths:
            print(f"  - {path}")
        print("\nPlease run the PubMed scraper first (part-1-get-titles-links-pubmed.py)")
        return

    # Load articles
    df = load_articles(input_file)

    # Apply filters
    filtered_df = filter_articles(df)

    # Print exclusion summary
    print_exclusion_summary(filtered_df)

    # Print sample included articles
    print_sample_included(filtered_df, num_samples=5)

    # Save results
    save_results(filtered_df, output_dir)

    # Final summary
    included_count = filtered_df['included'].sum()
    print("\n" + "=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)
    print(f"Total articles processed: {len(filtered_df)}")
    print(f"Articles for manual review: {included_count}")
    print(f"Target range: 30-50 articles")

    if 30 <= included_count <= 50:
        print(" Within target range!")
    elif included_count < 30:
        print("� Below target - consider relaxing criteria")
    else:
        print("� Above target - consider stricter criteria")

    print("=" * 70)

    return filtered_df


if __name__ == "__main__":
    filtered_df = main()

"""
Part 3: ChatGPT API-Based Manual Review of Filtered Articles

This script uses the OpenAI API (GPT-4o-mini) to perform relevance classification
of filtered articles based on the "Vibe Science" paper themes.

Categories:
1. AI Hallucinations & Fabrication
2. Research Integrity
3. Peer Review Integrity
4. Reproducibility Crisis
5. Transparency Deficit
6. Cascade Effect / Misinformation

Target: 15-20 papers for final review
Must include: Bibliography papers (PMIDs: 41013533, 40653157, 40124128, 38239338)
"""

import pandas as pd
import os
import json
import time
from openai import OpenAI
from pathlib import Path
from dotenv import load_dotenv

# =============================================================================
# CONFIGURATION
# =============================================================================
load_dotenv(Path(__file__).parent / ".env")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = "gpt-5.1"
# Input/Output paths (update for local execution if re-running against your own OpenAI key)
_BASE_DIR = Path(__file__).resolve().parent.parent / "data"
INPUT_PATH = str(_BASE_DIR / "pubmed_624_filtering_results.csv")
OUTPUT_PATH = str(_BASE_DIR / "pubmed_39_gpt51_reviewed.csv")

# Bibliography PMIDs that must be included
BIBLIOGRAPHY_PMIDS = {41013533, 40653157, 40124128, 38239338}

# Target number of papers
MIN_PAPERS = 15
MAX_PAPERS = 20

# Categories for classification
CATEGORIES = [
    "AI Hallucinations & Fabrication",
    "Research Integrity",
    "Peer Review Integrity",
    "Reproducibility Crisis",
    "Transparency Deficit",
    "Cascade Effect / Misinformation"
]

# Vibe Science paper context for the prompt
VIBE_SCIENCE_CONTEXT = """
The "Vibe Science" paper examines how AI threatens scientific rigor. Key themes include:

1. "Vibe Science" - AI-generated research that appears rigorous but lacks epistemic substance
2. AI Hallucinations - LLMs fabricating citations, data, or content (e.g., 19.9% fabricated citations)
3. Data Poisoning - 0.001% token corruption causing 4.8-11% more harmful model outputs
4. Cascade Effect - Misinformation spreading through AI-generated content in literature
5. Peer Review Crisis - 6.5-16.9% of peer reviews may be AI-generated
6. Reproducibility - AI undermining scientific reproducibility
7. Transparency Deficit - Lack of AI disclosure in research
8. Three Interventions Proposed: prediction-based evaluation, specialist red-team validation, transparent AI documentation
"""


def create_review_prompt(title: str, abstract: str) -> str:
    """Create the prompt for ChatGPT to review an article."""
    return f"""You are reviewing articles for inclusion in a systematic literature review about "Vibe Science" - how AI/LLMs threaten scientific rigor and research integrity.

{VIBE_SCIENCE_CONTEXT}

ARTICLE TO REVIEW:
Title: {title}

Abstract: {abstract}

TASK:
1. Evaluate if this article is HIGHLY RELEVANT to the Vibe Science themes listed above.
2. If relevant, classify it into ONE primary category from:
   - AI Hallucinations & Fabrication
   - Research Integrity
   - Peer Review Integrity
   - Reproducibility Crisis
   - Transparency Deficit
   - Cascade Effect / Misinformation

3. Provide a relevance score from 1-10 (10 = most relevant to Vibe Science themes)

RESPOND IN THIS EXACT JSON FORMAT:
{{
    "decision": "Include" or "Exclude",
    "relevance_score": <1-10>,
    "primary_category": "<category or 'N/A' if excluded>",
    "reasoning": "<brief 1-2 sentence explanation>"
}}

IMPORTANT INCLUSION GUIDANCE:
- Include papers about AI/LLM threats to scientific integrity
- Include papers about reporting guidelines and transparency standards for AI research
- Include papers about peer review integrity with AI/LLMs
- Include papers about reproducibility concerns with AI-generated content
- Include papers about research misconduct enabled by AI (papermills, fabrication)
- Include papers about ethical frameworks for AI in research
- EXCLUDE papers focused purely on clinical AI accuracy (diagnosis, treatment) without research integrity discussion
- EXCLUDE papers about AI for patient education without research implications
"""


def review_article_with_gpt(client: OpenAI, title: str, abstract: str) -> dict:
    """Use GPT-4o-mini to review a single article."""
    prompt = create_review_prompt(title, abstract)

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "You are an expert in research integrity and scientific methodology. Respond only with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,  # Low temperature for consistency
            max_completion_tokens=300
        )

        content = response.choices[0].message.content.strip()

        # Parse JSON response
        # Handle potential markdown code blocks
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]

        result = json.loads(content)
        return result

    except json.JSONDecodeError as e:
        print(f"  JSON parse error: {e}")
        print(f"  Raw response: {content[:200]}")
        return {
            "decision": "Exclude",
            "relevance_score": 0,
            "primary_category": "N/A",
            "reasoning": f"JSON parse error: {str(e)}"
        }
    except Exception as e:
        print(f"  API error: {e}")
        return {
            "decision": "Exclude",
            "relevance_score": 0,
            "primary_category": "N/A",
            "reasoning": f"API error: {str(e)}"
        }


def main():
    print("=" * 70)
    print("Part 3: ChatGPT API-Based Review of Filtered Articles")
    print(f"Model: {MODEL}")
    print("=" * 70)

    # Initialize OpenAI client
    client = OpenAI(api_key=OPENAI_API_KEY)

    # Load input file
    if not os.path.exists(INPUT_PATH):
        print(f"ERROR: Input file not found: {INPUT_PATH}")
        return None

    df = pd.read_csv(INPUT_PATH)
    print(f"\nLoaded {len(df)} articles from filtered results")

    # Initialize result columns
    df['ChatGPT_Manual_Review'] = ''
    df['Relevance_Score'] = 0
    df['Primary_Category'] = ''
    df['Review_Reasoning'] = ''

    # Review each article
    print(f"\nReviewing articles with {MODEL}...")
    print("-" * 70)

    for idx, row in df.iterrows():
        pmid = int(row['pmid'])
        title = str(row['title'])
        abstract = str(row['abstract'])

        print(f"[{idx+1}/{len(df)}] PMID {pmid}: {title[:50]}...")

        # Call GPT API
        result = review_article_with_gpt(client, title, abstract)

        # Store results
        df.at[idx, 'ChatGPT_Manual_Review'] = result.get('decision', 'Exclude')
        df.at[idx, 'Relevance_Score'] = result.get('relevance_score', 0)
        df.at[idx, 'Primary_Category'] = result.get('primary_category', 'N/A')
        df.at[idx, 'Review_Reasoning'] = result.get('reasoning', '')

        print(f"  -> {result.get('decision')} (Score: {result.get('relevance_score')}) - {result.get('primary_category')}")

        # Small delay to avoid rate limiting
        time.sleep(0.5)

    # Force include bibliography papers
    print(f"\n{'=' * 70}")
    print("Ensuring bibliography papers are included...")
    for pmid in BIBLIOGRAPHY_PMIDS:
        mask = df['pmid'] == pmid
        if mask.any():
            if df.loc[mask, 'ChatGPT_Manual_Review'].values[0] != 'Include':
                df.loc[mask, 'ChatGPT_Manual_Review'] = 'Include'
                df.loc[mask, 'Review_Reasoning'] = 'BIBLIOGRAPHY PAPER - Auto-included'
                print(f"  Force-included bibliography PMID {pmid}")

    # Check if we need to adjust to hit 15-20 target
    included = df[df['ChatGPT_Manual_Review'] == 'Include']
    include_count = len(included)

    print(f"\n{'=' * 70}")
    print(f"Initial include count: {include_count}")

    if include_count > MAX_PAPERS:
        # Too many - exclude lowest scoring non-bibliography papers
        print(f"Too many papers ({include_count}). Trimming to {MAX_PAPERS}...")

        # Sort by relevance score, keep bibliography papers
        included_sorted = included.sort_values('Relevance_Score', ascending=False)

        keep_count = 0
        for idx, row in included_sorted.iterrows():
            pmid = int(row['pmid'])
            if pmid in BIBLIOGRAPHY_PMIDS:
                continue  # Always keep bibliography

            if keep_count >= MAX_PAPERS - len(BIBLIOGRAPHY_PMIDS):
                df.at[idx, 'ChatGPT_Manual_Review'] = 'Exclude'
                df.at[idx, 'Review_Reasoning'] = 'Trimmed - lower relevance score'
            else:
                keep_count += 1

    elif include_count < MIN_PAPERS:
        # Too few - include more by relevance score
        print(f"Too few papers ({include_count}). Adding more based on relevance...")

        excluded = df[df['ChatGPT_Manual_Review'] == 'Exclude']
        excluded_sorted = excluded.sort_values('Relevance_Score', ascending=False)

        needed = MIN_PAPERS - include_count
        added = 0
        for idx, row in excluded_sorted.iterrows():
            if added >= needed:
                break
            if row['Relevance_Score'] >= 4:  # Lower threshold to meet target
                df.at[idx, 'ChatGPT_Manual_Review'] = 'Include'
                df.at[idx, 'Review_Reasoning'] = row['Review_Reasoning'] + ' [Added to meet minimum]'
                added += 1

    # Final counts
    final_included = df[df['ChatGPT_Manual_Review'] == 'Include']
    final_count = len(final_included)
    final_excluded = len(df) - final_count

    print(f"\n{'=' * 70}")
    print("FINAL REVIEW RESULTS")
    print(f"{'=' * 70}")
    print(f"Total articles reviewed: {len(df)}")
    print(f"Included: {final_count}")
    print(f"Excluded: {final_excluded}")

    # Category breakdown
    print(f"\n{'=' * 70}")
    print("CATEGORY BREAKDOWN")
    print(f"{'=' * 70}")
    category_counts = final_included['Primary_Category'].value_counts()
    for cat, count in category_counts.items():
        print(f"  {cat}: {count}")

    # Bibliography paper status
    print(f"\n{'=' * 70}")
    print("BIBLIOGRAPHY PAPER STATUS")
    print(f"{'=' * 70}")
    for pmid in BIBLIOGRAPHY_PMIDS:
        row = df[df['pmid'] == pmid]
        if len(row) > 0:
            status = row['ChatGPT_Manual_Review'].values[0]
            category = row['Primary_Category'].values[0]
            title = row['title'].values[0][:50] + "..."
            print(f"PMID {pmid}: {status} - {category}")
            print(f"  {title}")

    # Show included papers
    print(f"\n{'=' * 70}")
    print(f"INCLUDED PAPERS ({final_count} total)")
    print(f"{'=' * 70}")
    for idx, row in final_included.iterrows():
        pmid = int(row['pmid'])
        bib_marker = " [BIBLIOGRAPHY]" if pmid in BIBLIOGRAPHY_PMIDS else ""
        print(f"\nPMID {pmid}{bib_marker}")
        print(f"  Title: {row['title'][:65]}...")
        print(f"  Category: {row['Primary_Category']}")
        print(f"  Score: {row['Relevance_Score']}")
        print(f"  Reason: {row['Review_Reasoning'][:80]}")

    # Save outputs
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"\n{'=' * 70}")
    print(f"Full results saved to: {OUTPUT_PATH}")

    # Save included only
    included_path = OUTPUT_PATH.replace('.csv', '_included_only.csv')
    final_included.to_csv(included_path, index=False)
    print(f"Included papers only saved to: {included_path}")
    print(f"{'=' * 70}")

    return df


if __name__ == "__main__":
    result_df = main()

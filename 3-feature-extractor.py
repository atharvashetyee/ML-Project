"""
IPO Feature Extraction Pipeline
Extracts key features from RHP sections for ML-based IPO analysis
"""

import os
import re
import pandas as pd
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Configuration
RHP_SECTIONS_DIR = "rhp_sections"
OUTPUT_CSV = "ipo_features.csv"


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def extract_numbers_from_text(text, pattern, multiline=False):
    """Extract numerical values using regex patterns"""
    flags = re.IGNORECASE | re.MULTILINE if multiline else re.IGNORECASE
    matches = re.findall(pattern, text, flags)
    
    # Convert to float, handling Indian number format (lakhs, crores)
    numbers = []
    for match in matches:
        try:
            # Remove commas and convert to float
            num_str = match.replace(',', '').strip()
            numbers.append(float(num_str))
        except (ValueError, AttributeError):
            continue
    
    return numbers


def count_keyword_occurrences(text, keywords, case_sensitive=False):
    """Count occurrences of keywords in text"""
    count = 0
    flags = 0 if case_sensitive else re.IGNORECASE
    
    for keyword in keywords:
        pattern = r'\b' + re.escape(keyword) + r'\b'
        matches = re.findall(pattern, text, flags)
        count += len(matches)
    
    return count


def extract_year_from_filename(filename):
    """Extract year from RHP filename (e.g., Dec_03_2025_CORONA_...)"""
    match = re.search(r'(\d{4})', filename)
    if match:
        return int(match.group(1))
    return None


def read_section_file(section_path):
    """Read section file and return text content"""
    try:
        with open(section_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"⚠️ Error reading {section_path}: {e}")
        return ""


def calculate_cagr(start_value, end_value, num_years):
    """Calculate Compound Annual Growth Rate"""
    if start_value <= 0 or num_years <= 0:
        return None
    
    try:
        cagr = ((end_value / start_value) ** (1 / num_years)) - 1
        return round(cagr, 4)
    except:
        return None


# ============================================================================
# MODULE 1: RISK SIGNALS EXTRACTOR
# ============================================================================

def extract_risk_signals(legal_section_path, general_section_path=None):
    """
    Extract risk-related metrics from legal section
    Returns: dict with risk_count, regulatory_risk_count, litigation_risk_flag, concentration_flag
    """
    text = read_section_file(legal_section_path)
    
    if not text:
        return {
            'risk_count': None,
            'regulatory_risk_count': None,
            'litigation_risk_flag': 0,
            'concentration_flag': 0
        }
    
    # Count total risks - look for risk factor patterns
    # Common patterns: numbered lists, bullet points, "Risk Factor #"
    risk_patterns = [
        r'(?:^|\n)\s*[\d]+\.\s+',  # Numbered list items
        r'(?:^|\n)\s*[•·▪]\s+',      # Bullet points
        r'Risk Factor \d+',           # "Risk Factor 1", etc.
    ]
    
    total_risks = 0
    for pattern in risk_patterns:
        matches = re.findall(pattern, text, re.MULTILINE)
        total_risks += len(matches)
    
    # If no numbered patterns found, estimate by counting paragraphs in risk section
    if total_risks == 0:
        # Count paragraphs (text between double newlines or after bullets)
        paragraphs = [p.strip() for p in text.split('\n') if len(p.strip()) > 100]
        total_risks = len(paragraphs) // 3  # Rough estimate
    
    # Count regulatory risks
    regulatory_keywords = [
        'regulatory', 'regulation', 'compliance', 'SEBI', 'RBI', 
        'government approval', 'license', 'licensing', 'permit',
        'statutory', 'legal requirement', 'regulatory authority'
    ]
    regulatory_risk_count = count_keyword_occurrences(text, regulatory_keywords)
    
    # Litigation risk flag
    litigation_keywords = [
        'litigation', 'legal proceedings', 'lawsuit', 'pending cases',
        'legal action', 'court case', 'arbitration'
    ]
    litigation_mentions = count_keyword_occurrences(text, litigation_keywords)
    litigation_flag = 1 if litigation_mentions > 0 else 0
    
    # Customer/Supplier concentration flag
    concentration_keywords = [
        'customer concentration', 'concentrated customer', 'top customers',
        'supplier dependency', 'single customer', 'limited number of customers',
        'few customers', 'customer dependence', 'supplier concentration'
    ]
    concentration_mentions = count_keyword_occurrences(text, concentration_keywords)
    concentration_flag = 1 if concentration_mentions > 0 else 0
    
    return {
        'risk_count': total_risks,
        'regulatory_risk_count': regulatory_risk_count,
        'litigation_risk_flag': litigation_flag,
        'concentration_flag': concentration_flag
    }


# ============================================================================
# MODULE 2: FINANCIAL METRICS EXTRACTOR (MOST IMPORTANT)
# ============================================================================

def extract_financial_metrics(financial_section_path):
    """
    Extract financial metrics from financial section
    Returns: dict with revenue, PAT, CFO, debt, equity, and computed ratios
    """
    text = read_section_file(financial_section_path)
    
    if not text:
        return {
            'revenue_fy2023': None, 'revenue_fy2024': None, 'revenue_fy2025': None,
            'revenue_cagr': None,
            'pat_fy2025': None,
            'cfo_fy2025': None,
            'cfo_to_pat': None,
            'debt_fy2025': None,
            'equity_fy2025': None,
            'debt_to_equity': None
        }
    
    # Look for "Restated Consolidated Statement of Profit and Loss" table
    # Extract Revenue - search for pattern "Revenue from operations 30 <value> Year ended 31 March 2025 <value>"
    # The format is: Revenue from operations [notenum] [q1_value] [fy2025] [fy2024] [fy2023]
    
    # Try to find revenue from operations with following values
    revenue_match = re.search(
        r'Revenue\s+from\s+operations.*?(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)',
        text,
        re.IGNORECASE
    )
    
    if revenue_match:
        # Values are typically: Q1 2025, FY2025, FY2024, FY2023
        revenue_2025 = float(revenue_match.group(2).replace(',', ''))
        revenue_2024 = float(revenue_match.group(3).replace(',', ''))
        revenue_2023 = float(revenue_match.group(4).replace(',', ''))
    else:
        revenue_2023 = None
        revenue_2024 = None
        revenue_2025 = None
    
    # Extract PAT - "Profit after tax for the period / year"
    pat_match =re.search(
        r'Profit\s+after\s+tax\s+for\s+the\s+(?:period|year).*?(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)',
        text,
        re.IGNORECASE
    )
    
    if pat_match:
        pat_2025 = float(pat_match.group(2).replace(',', ''))
    else:
        pat_2025 = None
    
    # Extract Operating Cash Flow - "Net cash generated from operating activities"
    cfo_match = re.search(
        r'Net\s+cash\s+generated\s+from\s+operating\s+activities.*?(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)',
        text,
        re.IGNORECASE
    )
    
    if cfo_match:
        cfo_2025 = float(cfo_match.group(2).replace(',', ''))
    else:
        cfo_2025 = None
    
    # Extract Total Equity - "Total equity"
    equity_match = re.search(
        r'Total\s+equity\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)\s+(\d+[\d,\.]+)',
        text,
        re.IGNORECASE
    )
    
    if equity_match:
        equity_2025 = float(equity_match.group(2).replace(',', ''))
    else:
        equity_2025 = None
    
    # Extract Total Borrowings (Debt)  - look in both current and non-current liabilities
    # Pattern: "Borrowings" followed by numbers
    borrowings_pattern = r'Borrowings\s+\d+\s+([\d,\.]+)'
    borrowings_matches = re.findall(borrowings_pattern, text, re.IGNORECASE)
    
    # Sum all borrowings (current + non-current)
    debt_2025 = None
    if borrowings_matches:
        try:
            debt_2025 = sum([float(b.replace(',', '')) for b in borrowings_matches[:2]])  # Take first 2 (non-current + current)
        except:
            debt_2025 = None
            
    # Compute Revenue CAGR
    revenue_cagr = None
    if revenue_2023 and revenue_2025:
        revenue_cagr = calculate_cagr(revenue_2023, revenue_2025, 2)
    
    # Compute CFO to PAT ratio
    cfo_to_pat = None
    if cfo_2025 and pat_2025 and pat_2025 != 0:
        cfo_to_pat = round(cfo_2025 / pat_2025, 4)
    
    # Compute Debt to Equity ratio
    debt_to_equity = None
    if debt_2025 is not None and equity_2025 and equity_2025 != 0:
        debt_to_equity = round(debt_2025 / equity_2025, 4)
    
    return {
        'revenue_fy2023': revenue_2023,
        'revenue_fy2024': revenue_2024,
        'revenue_fy2025': revenue_2025,
        'revenue_cagr': revenue_cagr,
        'pat_fy2025': pat_2025,
        'cfo_fy2025': cfo_2025,
        'cfo_to_pat': cfo_to_pat,
        'debt_fy2025': debt_2025,
        'equity_fy2025': equity_2025,
        'debt_to_equity': debt_to_equity
    }


# ============================================================================
# MODULE 3: OFFER INTENT SIGNALS EXTRACTOR
# ============================================================================

def extract_offer_signals(offer_section_path, intro_section_path=None):
    """
    Extract offer details and use of proceeds
    Returns: dict with fresh issue, OFS, and use of proceeds breakdown
    """
    text = read_section_file(offer_section_path)
    
    # Also try intro section if available
    if intro_section_path:
        intro_text = read_section_file(intro_section_path)
        text = text + "\n" + intro_text
    
    if not text:
        return {
            'fresh_issue_amount': None,
            'ofs_amount': None,
            'total_offer_size': None,
            'ofs_pct': None,
            'capex_amount': None,
            'capex_pct': None,
            'debt_repayment_amount': None,
            'debt_repayment_pct': None
        }
    
    # Extract Fresh Issue amount
    fresh_pattern = r'(?:Fresh issue|New issue).*?(?:₹|Rs\.?|INR)\s*(\d+[\d,\.]+)\s*(?:million|crore|lakh)?'
    fresh_values = extract_numbers_from_text(text, fresh_pattern)
    fresh_issue = fresh_values[0] if fresh_values else 0
    
    # Extract OFS (Offer for Sale) amount
    ofs_pattern = r'(?:Offer for [Ss]ale|OFS).*?(?:₹|Rs\.?|INR)\s*(\d+[\d,\.]+)\s*(?:million|crore|lakh)?'
    ofs_values = extract_numbers_from_text(text, ofs_pattern)
    ofs_amount = ofs_values[0] if ofs_values else 0
    
    # If OFS not found, try "aggregating up to"
    if ofs_amount == 0:
        aggregating_pattern = r'aggregating up to.*?(?:₹|Rs\.?|INR)\s*(\d+[\d,\.]+)\s*million'
        agg_values = extract_numbers_from_text(text, aggregating_pattern)
        ofs_amount = agg_values[0] if agg_values else 0
    
    # Calculate total offer size
    total_offer = fresh_issue + ofs_amount if (fresh_issue or ofs_amount) else None
    
    # Extract use of proceeds - Capex
    capex_pattern = r'(?:[Cc]apital expenditure|[Cc]apex).*?(?:₹|Rs\.?|INR)\s*(\d+[\d,\.]+)\s*(?:million|crore)?'
    capex_values = extract_numbers_from_text(text, capex_pattern)
    capex_amount = capex_values[0] if capex_values else 0
    
    # Extract use of proceeds - Debt repayment
    debt_repay_pattern = r'(?:[Dd]ebt repayment|[Rr]epay.*?debt|[Rr]epayment.*?loan).*?(?:₹|Rs\.?|INR)\s*(\d+[\d,\.]+)\s*(?:million|crore)?'
    debt_repay_values = extract_numbers_from_text(text, debt_repay_pattern)
    debt_repayment = debt_repay_values[0] if debt_repay_values else 0
    
    # Calculate percentages
    ofs_pct = round((ofs_amount / total_offer * 100), 2) if total_offer and total_offer > 0 else None
    capex_pct = round((capex_amount / total_offer * 100), 2) if total_offer and total_offer > 0 else None
    debt_pct = round((debt_repayment / total_offer * 100), 2) if total_offer and total_offer > 0 else None
    
    return {
        'fresh_issue_amount': fresh_issue if fresh_issue > 0 else None,
        'ofs_amount': ofs_amount if ofs_amount > 0 else None,
        'total_offer_size': total_offer,
        'ofs_pct': ofs_pct,
        'capex_amount': capex_amount if capex_amount > 0 else None,
        'capex_pct': capex_pct,
        'debt_repayment_amount': debt_repayment if debt_repayment > 0 else None,
        'debt_repayment_pct': debt_pct
    }


# ============================================================================
# MODULE 4: METADATA EXTRACTOR
# ============================================================================

def extract_metadata(company_section_dir, company_folder_name):
    """
    Extract company metadata (name, year, industry)
    Returns: dict with ipo_id, company_name, year, industry
    """
    # Extract company name from folder name
    # Format: Dec_03_2025_CORONA_Remedies_Limited_-_RHP_part1
    company_name = company_folder_name.replace('_RHP_part1', '').replace('_RHP_part2', '')
    company_name = company_name.replace('_-_', ' ').replace('_', ' ')
    
    # Remove date prefix (e.g., "Dec 03 2025 ")
    company_name = re.sub(r'^[A-Za-z]+\s+\d+\s+\d{4}\s+', '', company_name).strip()
    
    # Extract year
    year = extract_year_from_filename(company_folder_name)
    
    # Try to extract industry from SECTION_IV_ABOUT.txt
    industry = None
    about_path = Path(company_section_dir) / "SECTION_IV_ABOUT.txt"
    if about_path.exists():
        about_text = read_section_file(str(about_path))
        
        # Look for industry keywords
        industry_patterns = {
            'Pharmaceutical': r'pharmaceutical|pharma|drug|medicine',
            'Technology': r'technology|software|IT services|digital',
            'Manufacturing': r'manufacturing|production|factory',
            'Financial Services': r'financial services|banking|NBFC|insurance',
            'Healthcare': r'healthcare|hospital|medical services',
            'Retail': r'retail|e-commerce|consumer',
            'Real Estate': r'real estate|property|construction',
        }
        
        for industry_name, pattern in industry_patterns.items():
            if re.search(pattern, about_text, re.IGNORECASE):
                industry = industry_name
                break
    
    # Generate IPO ID
    ipo_id = f"{company_name.replace(' ', '_')}_{year}" if year else company_name.replace(' ', '_')
    
    return {
        'ipo_id': ipo_id,
        'company_name': company_name,
        'year': year,
        'industry': industry
    }


# ============================================================================
# MAIN PIPELINE
# ============================================================================

def process_ipo_sections(company_section_dir, company_folder_name):
    """
    Process all sections for one IPO and return feature row
    """
    print(f"Processing: {company_folder_name}")
    
    section_dir_path = Path(company_section_dir)
    
    # Define section file paths
    legal_section = section_dir_path / "SECTION_VI_LEGAL.txt"
    financial_section = section_dir_path / "SECTION_V_FINANCIAL.txt"
    offer_section = section_dir_path / "SECTION_VII_OFFER.txt"
    intro_section = section_dir_path / "SECTION_III_INTRODUCTION.txt"
    
    # Extract features from each module
    metadata = extract_metadata(company_section_dir, company_folder_name)
    
    risk_signals = extract_risk_signals(
        str(legal_section) if legal_section.exists() else None
    )
    
    financial_metrics = extract_financial_metrics(
        str(financial_section) if financial_section.exists() else None
    )
    
    offer_signals = extract_offer_signals(
        str(offer_section) if offer_section.exists() else None,
        str(intro_section) if intro_section.exists() else None
    )
    
    # Combine into single feature row
    feature_row = {
        **metadata,
        **risk_signals,
        **financial_metrics,
        **offer_signals
    }
    
    return feature_row


def process_all_ipos(rhp_sections_dir=RHP_SECTIONS_DIR, output_csv=OUTPUT_CSV):
    """
    Process all IPO directories and create CSV
    """
    print(f"📊 Starting IPO Feature Extraction Pipeline\n")
    print(f"Input directory: {rhp_sections_dir}")
    print(f"Output CSV: {output_csv}\n")
    
    all_features = []
    sections_dir = Path(rhp_sections_dir)
    
    if not sections_dir.exists():
        print(f"❌ Error: Directory {rhp_sections_dir} not found")
        return
    
    # Get all company directories
    company_dirs = [d for d in sections_dir.iterdir() if d.is_dir()]
    
    print(f"Found {len(company_dirs)} IPO(s) to process\n")
    
    for company_dir in company_dirs:
        try:
            feature_row = process_ipo_sections(str(company_dir), company_dir.name)
            all_features.append(feature_row)
            print(f"  ✅ Extracted features")
        except Exception as e:
            print(f"  ⚠️ Error: {e}")
            continue
    
    # Convert to DataFrame
    if all_features:
        df = pd.DataFrame(all_features)
        
        # Reorder columns for better readability
        column_order = [
            'ipo_id', 'company_name', 'year', 'industry',
            'revenue_fy2023', 'revenue_fy2024', 'revenue_fy2025', 'revenue_cagr',
            'pat_fy2025', 'cfo_fy2025', 'cfo_to_pat',
            'debt_fy2025', 'equity_fy2025', 'debt_to_equity',
            'risk_count', 'regulatory_risk_count', 'litigation_risk_flag', 'concentration_flag',
            'fresh_issue_amount', 'ofs_amount', 'total_offer_size', 'ofs_pct',
            'capex_amount', 'capex_pct', 'debt_repayment_amount', 'debt_repayment_pct'
        ]
        
        df = df[column_order]
        
        # Save to CSV
        df.to_csv(output_csv, index=False)
        
        print(f"\n✅ Feature extraction complete!")
        print(f"📁 Output saved to: {output_csv}")
        print(f"📊 Total IPOs processed: {len(df)}")
        print(f"\nPreview of extracted features:")
        print(df.to_string())
        
        return df
    else:
        print("❌ No features extracted")
        return None


if __name__ == "__main__":
    process_all_ipos()

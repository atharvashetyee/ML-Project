"""
Fixed RHP Section Extraction Script
This script properly extracts sections from RHP text files that have all content on a single line.
"""

import os
import re

INPUT_DIR = "rhp_text"
OUTPUT_DIR = "rhp_sections"

os.makedirs(OUTPUT_DIR, exist_ok=True)


def split_sections(text: str):
    """Extract sections from RHP text that may be on a single line."""
    
    # Find all section headers using a pattern that limits section name length
    # Pattern matches: SECTION I – GENERAL (with various dash types)
    # We limit the section name to a reasonable length (50 characters max)
    pattern = re.compile(
        r'SECTION\s+([IVXLC]+)\s*[-–—]\s*([A-Z][A-Z\s]{1,50}?)(?=\s+[A-Z]|\s*[-–—]|$)',
        re.IGNORECASE
    )
    
    matches = list(pattern.finditer(text))
    sections = {}
    
    if not matches:
        print("⚠️ No section headers found in text")
        return sections
    
    # Filter matches to avoid duplicates and keep only valid section headers
    filtered_matches = []
    seen_positions = set()
    
    for match in matches:
        # Check if this is a new unique position
        if match.start() not in seen_positions:
            section_name = match.group(2).strip()
            # Only keep if section name is reasonable length and doesn't contain too many consecutive caps
            if 5 <= len(section_name) <= 50:
                filtered_matches.append(match)
                seen_positions.add(match.start())
    
    for i, match in enumerate(filtered_matches):
        # Build the section title from the match
        roman_numeral = match.group(1).strip()
        section_name = match.group(2).strip()
        section_title = f"SECTION {roman_numeral} – {section_name}"
        
        start = match.end()
        
        # Find the end of this section (start of next section or end of text)
        if i + 1 < len(filtered_matches):
            end = filtered_matches[i + 1].start()
        else:
            end = len(text)
        
        # Extract and clean the section content
        content = text[start:end].strip()
        
        # Only add non-empty sections with reasonable content length
        if content and len(content) > 100:  # Filter out very small sections
            sections[section_title] = content
    
    return sections


def sanitize(name: str):
    """Sanitize section name for use as filename."""
    return re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')


def process_all_files():
    """Process all RHP text files and extract sections."""
    files = [f for f in os.listdir(INPUT_DIR) if f.endswith(".txt")]

    print(f"📄 Found {len(files)} RHP text files\n")

    for file in files:
        file_path = os.path.join(INPUT_DIR, file)
        
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
        
        # Try to find the first actual section to skip TOC
        # Look for pattern like "1 SECTION I – GENERAL DEFINITIONS" or just "SECTION I – GENERAL"
        first_section_match = re.search(
            r'(?:^|\s)[0-9]*\s*SECTION\s+I\s*[-–—]\s*GENERAL',
            text,
            re.IGNORECASE
        )
        
        if first_section_match:
            # Start from the beginning of SECTION I
            section_start = first_section_match.start()
            # Adjust to start from 'SECTION' keyword
            adjusted_start = text.find('SECTION', section_start)
            if adjusted_start != -1:
                text = text[adjusted_start:]
        
        # Extract sections
        sections = split_sections(text)
        
        if not sections:
            print(f"⚠️ No sections found in {file}")
            continue
        
        # Create company directory
        company_dir = os.path.join(OUTPUT_DIR, file.replace(".txt", ""))
        os.makedirs(company_dir, exist_ok=True)
        
        # Save each section
        for title, content in sections.items():
            safe_title = sanitize(title)
            output_path = os.path.join(company_dir, f"{safe_title}.txt")
            
            with open(output_path, "w", encoding="utf-8") as out:
                out.write(content)
        
        print(f"✅ Sectioned: {file} ({len(sections)} sections)")
    
    print("\n🎯 All RHP files processed successfully")


if __name__ == "__main__":
    process_all_files()

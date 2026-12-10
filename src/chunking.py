"""Cut extracted document text into chunks (two strategies, to compare later)."""
from extract_text import DOCS_DIR, HEADING, extract_text

FIXED_SIZE = 120     # words per chunk
FIXED_OVERLAP = 25   # words repeated from the end of the previous chunk
SECTION_MAX = 200    # longer sections are split with the fixed method


def chunk_fixed(lines, size=FIXED_SIZE, overlap=FIXED_OVERLAP):
    """Strategy 1: fixed-size word windows that overlap, labelled with the section they start in."""
    words, word_sections = [], []
    section = "0"
    for line in lines:
        if HEADING.match(line):
            section = line.split()[0].rstrip(".")
        for word in line.split():
            words.append(word)
            word_sections.append(section)

    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append({"section": word_sections[start], "text": " ".join(words[start:start + size])})
        if start + size >= len(words):
            break
    return chunks


def chunk_by_section(lines, max_words=SECTION_MAX):
    """Strategy 2: one chunk per numbered section, with its parent heading for context."""
    sections = []
    current = {"section": "0", "lines": []}
    parent_heading = ""
    for line in lines:
        if HEADING.match(line):
            if current["lines"]:
                sections.append(current)
            number = line.split()[0].rstrip(".")
            if "." in number:
                current = {"section": number, "lines": [parent_heading, line]}
            else:
                parent_heading = line
                current = {"section": number, "lines": [line]}
        else:
            current["lines"].append(line)
    sections.append(current)

    chunks = []
    for section in sections:
        word_count = len(" ".join(section["lines"]).split())
        if word_count > max_words:
            pieces = [piece["text"] for piece in chunk_fixed(section["lines"], size=max_words)]
        else:
            pieces = ["\n".join(section["lines"])]
        for piece in pieces:
            chunks.append({"section": section["section"], "text": piece})
    return chunks


if __name__ == "__main__":
    for path in sorted(DOCS_DIR.iterdir()):
        lines = extract_text(path)
        fixed = chunk_fixed(lines)
        by_section = chunk_by_section(lines)
        numbers = ", ".join(chunk["section"] for chunk in by_section)
        print(f"{path.name}: fixed={len(fixed)}, sections={len(by_section)} -> {numbers}")

    example = chunk_by_section(extract_text(DOCS_DIR / "02_Refunds_Credits_Billing_Adjustments_Policy.pdf"))
    for chunk in example:
        if chunk["section"] == "2.2":
            print(f"\n--- Refunds policy, section 2.2 ---\n{chunk['text']}")

#!/usr/bin/env python3
import re
from pathlib import Path

TARGET_DIRS = [
    Path("/home/johnny/aiming-for-better/_guide"),
    Path("/home/johnny/aiming-for-better/_casestudies"),
    Path("/home/johnny/aiming-for-better/_articles"),
    Path("/home/johnny/aiming-for-better/_posts"),
]

VALID_EXTS = {".md", ".markdown"}


def strip_non_prose(text: str) -> str:
    """Remove inline code, Liquid tags, link URLs, and intra-word underscores."""
    text = re.sub(r"`[^`]+`", "", text)
    text = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", "", text)
    text = re.sub(r"\]\([^\)]+\)", "]()", text)
    # Ignore underscores inside snake_case words (e.g., variable_name)
    text = re.sub(r"(?<=[a-zA-Z0-9])_(?=[a-zA-Z0-9])", "", text)
    return text


def check_paragraph(para_lines: list[tuple[int, str]]) -> list[tuple[int, str, str]]:
    issues = []
    start_line = para_lines[0][0]

    for line_num, raw_line in para_lines:
        # Remove inline code before checking syntax
        line = re.sub(r"`[^`]+`", "", raw_line)

        # 1. Check for mismatched Liquid braces
        if line.count("{{") != line.count("}}"):
            issues.append((line_num, "Mismatched {{ }} Liquid braces", raw_line.strip()))
        if line.count("{%") != line.count("%}"):
            issues.append((line_num, "Mismatched {% %} Liquid tags", raw_line.strip()))

        # 2. Check for unclosed Kramdown {: ... } attributes
        if re.search(r"\{:[^}\n]*$", line):
            issues.append((line_num, "Unclosed Kramdown {: attribute", raw_line.strip()))

        # 3. Check for space before {: .class} or missing closing delimiter
        for match in re.finditer(r"\{:\s*\.[\w-]+[^}]*\}", line):
            idx = match.start()
            if idx == 0 or line[idx - 1].isspace():
                issues.append((line_num, "Space before {: .class} (renders literally)", raw_line.strip()))
            elif line[idx - 1] not in ("*", "_", "]", '"', "'"):
                issues.append((line_num, "Kramdown {: .class} missing closing * or _ before it", raw_line.strip()))

        # 4. Check for broken Markdown links
        if re.search(r"\]\s+\(", line):
            issues.append((line_num, "Space between ] and ( breaks link", raw_line.strip()))
        if re.search(r"\]\([^\)\n]*$", line):
            issues.append((line_num, "Unclosed link parenthesis (", raw_line.strip()))
        if line.count("[") != line.count("]"):
            issues.append((line_num, "Mismatched [ ] square brackets", raw_line.strip()))

    # 5. Check for unbalanced * or _ across the whole paragraph
    joined = " ".join(
        re.sub(r"^\s*[\*\-\+]\s+", "", line)  # strip leading list bullets
        for _, line in para_lines
    )
    # Skip horizontal rules
    if not re.match(r"^\s*[\*\-_]{3,}\s*$", joined):
        cleaned = strip_non_prose(joined)

        no_bold = cleaned.replace("**", "")
        if no_bold.count("*") % 2 != 0:
            issues.append((start_line, "Unbalanced * or ** in paragraph", para_lines[0][1].strip()))

        no_dunder = cleaned.replace("__", "")
        if no_dunder.count("_") % 2 != 0:
            issues.append((start_line, "Unbalanced _ or __ in paragraph", para_lines[0][1].strip()))

    return issues


def scan_file(filepath: Path) -> list[tuple[int, str, str]]:
    issues = []
    in_front_matter = False
    front_matter_done = False
    in_code_block = False
    current_para: list[tuple[int, str]] = []

    with filepath.open("r", encoding="utf-8") as f:
        for line_num, raw_line in enumerate(f, start=1):
            stripped = raw_line.strip()

            # Handle YAML front matter at top of file
            if line_num == 1 and stripped == "---":
                in_front_matter = True
                continue
            if in_front_matter:
                if stripped == "---":
                    in_front_matter = False
                    front_matter_done = True
                continue

            # Handle fenced code blocks
            if stripped.startswith("```"):
                if current_para:
                    issues.extend(check_paragraph(current_para))
                    current_para = []
                in_code_block = not in_code_block
                continue
            if in_code_block:
                continue

            # Blank line ends a paragraph
            if not stripped:
                if current_para:
                    issues.extend(check_paragraph(current_para))
                    current_para = []
                continue

            current_para.append((line_num, raw_line.rstrip("\n")))

    if current_para:
        issues.extend(check_paragraph(current_para))

    return issues


def main():
    total_files = 0
    total_issues = 0

    for folder in TARGET_DIRS:
        if not folder.exists():
            print(f"Skipping missing folder: {folder}")
            continue

        for filepath in sorted(folder.rglob("*")):
            if filepath.suffix.lower() not in VALID_EXTS:
                continue

            total_files += 1
            file_issues = scan_file(filepath)

            if file_issues:
                print(f"\n=== {filepath} ===")
                for line_num, reason, snippet in file_issues:
                    total_issues += 1
                    print(f"  Line {line_num}: [{reason}]")
                    print(f"    {snippet[:110]}")

    print(f"\nDone. Scanned {total_files} files and found {total_issues} potential issue(s).")


if __name__ == "__main__":
    main()

# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""The docs keep up with the program. CLAUDE.md has the rules."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "voice"))
from tools import DECLARATIONS  # noqa: E402

MAX_WORDS = 20  # in a sentence
README = ROOT / "README.md"
PAGES = [README, ROOT / "CLAUDE.md", *sorted({*(ROOT / "case").glob("*/README.md"), *(ROOT / "case/pi400").glob("*.md")}), *sorted((ROOT / "docs").glob("*.md"))]


def prose(page: Path) -> str:
    """The page without its code blocks."""
    return re.sub(r"^ *```.*?^ *```$", "", page.read_text(encoding="utf-8"), flags=re.DOTALL | re.MULTILINE)


def anchors(page: Path) -> set:
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.*)", prose(page), re.MULTILINE)}


def section(page: Path, heading: str) -> str:
    found = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", prose(page), re.DOTALL | re.MULTILINE)
    return found[1] if found else ""


def sentences(page: Path):
    """Every sentence, including those in lists and tables. Code counts as one word."""
    texts, new = [], True
    for line in prose(page).splitlines():
        line = line.strip()
        item = re.match(r"(?:[-*]|\d+\.) (.*)", line)
        if line.startswith("|"):
            texts += re.split(r"\||<br>", line)
            new = True
        elif not line or line.startswith(("#", "<")):
            new = True
        elif new or item:
            texts.append(item[1] if item else line)
            new = False
        else:
            texts[-1] += f" {line}"
    for text in texts:
        if " · " not in text:  # that is a list of links
            text = re.sub(r"`[^`]*`", "code", re.sub(r"\]\([^)]*\)", "", text).replace("[", "").replace("**", ""))
            yield from re.split(r"(?<=[.!?])[\")]*\s+", text.strip())


class DocsTest(unittest.TestCase):
    def test_no_machine_names_in_descriptions(self):
        """Such as sparky. They can be in commands, and in quoted examples."""
        for page in PAGES:
            if page.name != "CLAUDE.md":  # which has this rule
                for line in prose(page).splitlines():
                    with self.subTest(page=page.name, line=line):
                        self.assertNotRegex(re.sub(r'`[^`]*`|"[^"]*"', "", line), r"(?i)\bsparky")

    def test_sentences_are_short(self):
        for page in PAGES:
            for sentence in sentences(page):
                with self.subTest(page=page.name, sentence=sentence):
                    self.assertLessEqual(len(sentence.split()), MAX_WORDS)

    def test_links_work(self):
        for page in PAGES:
            for link in re.findall(r"\]\(([^)\s]+)\)", prose(page)):
                if link.startswith("http"):
                    continue
                file, _, anchor = link.partition("#")
                target = (page.parent / file).resolve() if file else page
                with self.subTest(page=page.name, link=link):
                    self.assertTrue(target.exists())
                    if anchor:
                        self.assertIn(anchor, anchors(target))

    def test_every_integration_has_a_page(self):
        """An integration is a module that connects to something."""
        modules = [m for m in (ROOT / "voice").glob("*.py") if re.search(r"^from net import|^import net\b", m.read_text(), re.MULTILINE)]
        self.assertGreaterEqual(len(modules), 4)
        for module in modules:
            with self.subTest(module.name):
                pages = [p for p in PAGES[2:] if f"`voice/{module.name}`" in section(p, "Where the code is")]
                self.assertTrue(pages, "Give it a page in docs/, with a section called Where the code is")
                self.assertTrue(any(f"](docs/{p.name}" in prose(README) for p in pages), "Link to its page from the README")

    def test_readme_has_every_tool_and_option(self):
        for tool in DECLARATIONS:
            with self.subTest(tool["name"]):
                self.assertTrue(f"| `{tool['name']}` |" in section(README, "Tools"), "Add it to the Tools table")
        options = re.findall(r'add_argument\("(--[a-z-]+)"', (ROOT / "voice" / "voice_loop.py").read_text())
        self.assertIn("--stt", options)
        for option in options:
            with self.subTest(option):
                self.assertTrue(re.search(rf"{option}(?![\w-])", prose(README)), "Add it to the README")


if __name__ == "__main__":
    unittest.main()

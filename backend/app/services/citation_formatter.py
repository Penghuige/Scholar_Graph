from __future__ import annotations

from app.models.schemas import PaperDetail


class CitationFormatter:
    """Formats paper details into BibTeX, APA, and MLA citation strings."""

    def format_bibtex(self, paper: PaperDetail) -> str:
        """Format paper as a BibTeX @article entry."""
        key = self._bibtex_key(paper)
        lines = [f"@{paper.openAlexId or 'article'}{{{key},"]

        title = self._escape_latex(paper.title)
        lines.append(f"  title={{{title}}},")

        author_str = " and ".join(a.name for a in paper.authorObjects)
        lines.append(f"  author={{{author_str}}},")

        year_str = str(paper.year) if paper.year else ""
        if year_str:
            lines.append(f"  year={{{year_str}}},")

        venue = paper.venue or "Preprint"
        lines.append(f"  journal={{{venue}}},")

        if paper.doi:
            lines.append(f"  doi={{{paper.doi}}},")

        lines.append("}")
        return "\n".join(lines)

    def format_apa(self, paper: PaperDetail) -> str:
        """Format paper as an APA 7th edition citation."""
        authors = self._apa_authors(paper)
        year = f"({paper.year})" if paper.year else "(n.d.)"
        title = paper.title

        parts = [f"{authors} {year}. {title}."]
        if paper.venue:
            parts.append(f"*{paper.venue}*.")
        if paper.doi:
            parts.append(f"https://doi.org/{paper.doi}")
        return " ".join(parts)

    def format_mla(self, paper: PaperDetail) -> str:
        """Format paper as an MLA 9th edition citation."""
        authors = self._mla_authors(paper)
        title = f'"{paper.title}."'
        parts = [f"{authors} {title}"]
        if paper.venue:
            parts.append(f"*{paper.venue}*.,")
        if paper.year:
            parts.append(f"{paper.year}.")
        return " ".join(parts)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _bibtex_key(self, paper: PaperDetail) -> str:
        """Generate a BibTeX citation key from openAlexId or first author + year."""
        if paper.openAlexId:
            return paper.openAlexId
        first_author = paper.authorObjects[0].name if paper.authorObjects else "unknown"
        last_name = first_author.split()[-1] if first_author else "unknown"
        year_str = str(paper.year) if paper.year else ""
        return f"{last_name}_{year_str}" if year_str else last_name

    def _apa_authors(self, paper: PaperDetail) -> str:
        """Format authors for APA style: 'Last, F. M., & Last, F. M.'"""
        if not paper.authorObjects:
            return ""
        names = [self._apa_name(a.name) for a in paper.authorObjects]
        if len(names) == 1:
            return names[0]
        if len(names) == 2:
            return f"{names[0]}, & {names[1]}"
        return f"{', '.join(names[:-1])}, & {names[-1]}"

    def _mla_authors(self, paper: PaperDetail) -> str:
        """Format authors for MLA style: 'Last, First, and First Last.'"""
        if not paper.authorObjects:
            return ""
        names = [self._mla_name(a.name, i) for i, a in enumerate(paper.authorObjects)]
        if len(names) == 1:
            return f"{names[0]}."
        if len(names) == 2:
            return f"{names[0]}, and {names[1]}."
        return f"{names[0]}, and {names[1]}."

    def _apa_name(self, name: str) -> str:
        """Convert 'First Last' to 'Last, F. M.' for APA."""
        parts = name.strip().split()
        if len(parts) == 0:
            return ""
        if len(parts) == 1:
            return parts[0]
        first_names = " ".join(parts[:-1])
        last_name = parts[-1]
        initials = " ".join(f"{p[0]}." for p in first_names.split())
        return f"{last_name}, {initials}"

    def _mla_name(self, name: str, index: int) -> str:
        """Convert 'First Last' to 'Last, First' for first author, 'First Last' for others."""
        parts = name.strip().split()
        if len(parts) == 0:
            return ""
        if len(parts) == 1:
            return parts[0]
        if index == 0:
            last_name = parts[-1]
            first_name = " ".join(parts[:-1])
            return f"{last_name}, {first_name}"
        return name

    def _escape_latex(self, text: str) -> str:
        """Escape special LaTeX characters."""
        replacements = {
            "&": r"\&",
            "%": r"\%",
            "$": r"\$",
            "#": r"\#",
            "_": r"\_",
            "{": r"\{",
            "}": r"\}",
            "~": r"\textasciitilde{}",
            "^": r"\textasciicircum{}",
        }
        for char, escaped in replacements.items():
            text = text.replace(char, escaped)
        return text

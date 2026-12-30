"""A small PDF layout on top of fpdf2.

Devanagari needs text shaping (conjuncts like क्ष and श्री, and vowel signs placed
before the consonant). fpdf2 does this with HarfBuzz when set_text_shaping is on,
using the bundled Noto Sans Devanagari font, with Noto Sans as the Latin fallback.
"""
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

FONTS = Path(__file__).parent / "fonts"
BRAND = (122, 46, 14)
INK = (43, 26, 18)
MUTED = (107, 90, 80)
LINE = (234, 222, 210)
TONE = {
    "required": (163, 34, 26), "optional": (29, 79, 145), "not_needed": (31, 107, 58), "unknown": (107, 90, 80),
    "possible": (29, 79, 145), "not_needed_yet": (31, 107, 58), "not_yet": (138, 90, 0), "not_suitable": (107, 90, 80),
}


class Doc(FPDF):
    def __init__(self, title: str, subtitle: str, footer_lines: list[str], lang: str = "mr"):
        super().__init__(format="A4")
        # English text set in the Devanagari font fell back to Latin glyph by glyph, and a
        # date that started a wrapped line came out as boxes ("3:)4"). English documents use
        # the Latin font first, with Devanagari as the fallback for names in Devanagari.
        self.main_font = "latin" if lang == "en" else "deva"
        self.title_text, self.subtitle, self.footer_lines = title, subtitle, footer_lines
        for style, weight in (("", "Regular"), ("B", "Bold")):
            self.add_font("deva", style, str(FONTS / f"NotoSansDevanagari-{weight}.ttf"))
            self.add_font("latin", style, str(FONTS / f"NotoSans-{weight}.ttf"))
        self.set_fallback_fonts(["deva" if self.main_font == "latin" else "latin"], exact_match=False)
        self.set_text_shaping(True)
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=30)
        self.set_title(title)
        self.set_creator("UdyamSaathi")
        self.add_page()
        self._cover()

    def multi_cell(self, w, h=None, text="", **kwargs):
        # Every block starts on a new line at the left margin unless a caller says otherwise.
        kwargs.setdefault("new_x", XPos.LMARGIN)
        kwargs.setdefault("new_y", YPos.NEXT)
        kwargs.setdefault("align", "L")  # fpdf2 justifies by default, which stretches URLs and Devanagari badly
        return super().multi_cell(w, h, text, **kwargs)

    # ---- page furniture ----
    def _cover(self):
        self.set_fill_color(*BRAND)
        self.rect(0, 0, self.w, 4, "F")
        self.set_y(14)
        self.font(20, bold=True, color=BRAND)
        self.multi_cell(0, 10, self.title_text)
        self.font(11, color=MUTED)
        self.multi_cell(0, 6, self.subtitle)
        self.ln(2)

    def footer(self):
        self.set_y(-24)
        self.set_draw_color(*LINE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1.5)
        self.font(7.5, color=MUTED)
        for line in self.footer_lines:
            self.multi_cell(0, 3.8, line)
        # The page-count alias is filled in after shaping, so draw it unshaped in the Latin font.
        self.set_text_shaping(False)
        self.set_font("latin", "", 7.5)
        self.set_xy(self.l_margin, -8)
        self.cell(0, 4, f"{self.page_no()} / {{nb}}", align="R")
        self.set_text_shaping(True)

    # ---- building blocks ----
    def font(self, size: float, bold: bool = False, color=INK):
        self.set_font(self.main_font, "B" if bold else "", size)
        self.set_text_color(*color)

    def section(self, text: str):
        if self.get_y() > self.h - 60:
            self.add_page()
        self.ln(4)
        self.font(13.5, bold=True, color=BRAND)
        self.multi_cell(0, 8, text)
        self.set_draw_color(*LINE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2.5)

    def para(self, text: str, size: float = 10.5, color=INK, bold: bool = False, gap: float = 1.5):
        self.font(size, bold=bold, color=color)
        self.multi_cell(0, size * 0.55, text)
        self.ln(gap)

    def small(self, text: str):
        self.para(text, size=8.5, color=MUTED, gap=1)

    def bullet(self, text: str, size: float = 10.5, marker: str = "-"):
        self.font(size)
        self.cell(6, size * 0.55, marker)
        self.multi_cell(0, size * 0.55, text)
        self.ln(1)

    def rows(self, pairs: list[tuple[str, str]], key_width: float = 82):
        """Label on the left, value on the right; long labels wrap."""
        for label, value in pairs:
            if self.get_y() > self.h - 40:
                self.add_page()
            y = self.get_y()
            self.font(10.5, color=MUTED)
            self.multi_cell(key_width, 6, label)
            y_label = self.get_y()
            self.set_xy(self.l_margin + key_width + 2, y)
            self.font(10.5, bold=True)
            self.multi_cell(0, 6, value, align="R")
            self.set_y(max(y_label, self.get_y()) + 0.8)

    def status_item(self, title: str, status_key: str, status_label: str, lines: list[str], stamp: str, verified: bool):
        if self.get_y() > self.h - 55:
            self.add_page()
        self.font(11, bold=True)
        self.multi_cell(0, 6, title)
        self.font(9.5, bold=True, color=TONE.get(status_key, MUTED))
        self.multi_cell(0, 5.5, status_label.upper() if status_label.isascii() else status_label)
        for line in lines:
            self.para(line, size=10)
        self.font(8, color=(31, 107, 58) if verified else (138, 90, 0))
        self.multi_cell(0, 4.2, stamp)
        self.ln(3)

    def render(self) -> bytes:
        self.alias_nb_pages()
        return bytes(self.output())

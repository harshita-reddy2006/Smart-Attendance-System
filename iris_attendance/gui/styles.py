"""
Shared PyQt5 stylesheet and colour palette for the touchscreen UI.
Dark theme optimised for an 800×480 display.
"""

# ── Palette ───────────────────────────────────────────────────────────────────
BG          = "#0a0c10"
SURFACE     = "#111520"
CARD        = "#161b28"
CARD2       = "#1c2235"
BORDER      = "rgba(99,145,255,0.18)"
ACCENT      = "#4f8aff"
IRIS        = "#00d4c4"
IRIS_DARK   = "#00a89b"
SUCCESS     = "#22c97b"
WARNING     = "#f5a623"
DANGER      = "#ff5b5b"
TEXT        = "#e8ecf4"
MUTED       = "#7a8499"
MONO_FONT   = "DejaVu Sans Mono, Consolas, monospace"

STYLESHEET = f"""
/* ── Base ── */
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: 'DejaVu Sans', Ubuntu, sans-serif;
    font-size: 15px;
}}

/* ── Scroll bars ── */
QScrollBar:vertical {{
    background: {SURFACE};
    width: 6px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: {MUTED};
    border-radius: 3px;
    min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

/* ── Line edits ── */
QLineEdit {{
    background: {CARD};
    border: 1px solid rgba(99,145,255,0.3);
    border-radius: 8px;
    padding: 8px 12px;
    color: {TEXT};
    font-size: 15px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus {{
    border: 1.5px solid {ACCENT};
}}

/* ── Push buttons ── */
QPushButton {{
    background: {CARD};
    border: 1px solid rgba(99,145,255,0.3);
    border-radius: 8px;
    padding: 9px 16px;
    color: {TEXT};
    font-size: 15px;
    font-weight: 500;
}}
QPushButton:hover {{
    background: {CARD2};
    border-color: {ACCENT};
}}
QPushButton:pressed {{
    background: rgba(79,138,255,0.15);
}}
QPushButton:disabled {{
    color: {MUTED};
    border-color: rgba(99,145,255,0.12);
}}

/* Primary button */
QPushButton#primary {{
    background: rgba(0,212,196,0.12);
    border: 1.5px solid rgba(0,212,196,0.45);
    color: {IRIS};
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background: rgba(0,212,196,0.22);
}}
QPushButton#primary:disabled {{
    color: {MUTED};
    border-color: rgba(0,212,196,0.15);
    background: transparent;
}}

/* Danger button */
QPushButton#danger {{
    background: rgba(255,91,91,0.1);
    border: 1px solid rgba(255,91,91,0.4);
    color: {DANGER};
}}
QPushButton#danger:hover {{
    background: rgba(255,91,91,0.2);
}}

/* ── Labels ── */
QLabel {{
    background: transparent;
}}
QLabel#title {{
    font-size: 15px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#subtitle {{
    font-size: 12px;
    color: {MUTED};
    font-family: {MONO_FONT};
    letter-spacing: 1px;
}}
QLabel#muted {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#iris-status {{
    font-family: {MONO_FONT};
    font-size: 12px;
    color: {MUTED};
}}
QLabel#timer {{
    font-family: {MONO_FONT};
    font-size: 24px;
    font-weight: 700;
    color: {IRIS};
}}
QLabel#stat-num {{
    font-family: {MONO_FONT};
    font-size: 22px;
    font-weight: 700;
}}

/* ── Frames / cards ── */
QFrame#card {{
    background: {CARD};
    border: 1px solid rgba(99,145,255,0.18);
    border-radius: 10px;
}}
QFrame#card2 {{
    background: {CARD2};
    border: 1px solid rgba(99,145,255,0.25);
    border-radius: 10px;
}}

/* ── List widget ── */
QListWidget {{
    background: {CARD};
    border: 1px solid rgba(99,145,255,0.18);
    border-radius: 8px;
    outline: none;
}}
QListWidget::item {{
    padding: 10px 12px;
    border-bottom: 1px solid rgba(99,145,255,0.08);
}}
QListWidget::item:selected {{
    background: rgba(79,138,255,0.15);
    color: {TEXT};
    border-left: 3px solid {ACCENT};
}}
QListWidget::item:hover {{
    background: rgba(255,255,255,0.03);
}}

/* ── Top bar ── */
QFrame#topbar {{
    background: {SURFACE};
    border-bottom: 1px solid rgba(99,145,255,0.15);
    border-radius: 0;
}}

/* ── Scan button ── */
QPushButton#scan-btn {{
    background: rgba(0,212,196,0.08);
    border: 1.5px solid rgba(0,212,196,0.4);
    color: {IRIS};
    font-family: {MONO_FONT};
    font-size: 13px;
    letter-spacing: 2px;
    border-radius: 6px;
    padding: 7px 18px;
}}
QPushButton#scan-btn:hover {{
    background: rgba(0,212,196,0.18);
}}
QPushButton#scan-btn:disabled {{
    color: {MUTED};
    border-color: rgba(0,212,196,0.15);
    background: transparent;
}}
"""

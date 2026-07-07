"""
html_wrapper.py
===============
Wraps a plain-text email body (as produced by the AI reply generator) inside a
fixed, well-tested branded HTML template. The LLM keeps writing clean text; this
layer guarantees a consistent, professional layout that never breaks - a header
band, readable typography, paragraph spacing, an optional call-to-action button,
and a signature footer.

Using a FIXED template (rather than asking the model for raw HTML) means the
markup is always valid and on-brand regardless of what the model returns.
"""

import html
import re

from django.conf import settings as dj_settings


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


BRAND = "#E0405C"
INK = "#1c2430"
MUTED = "#6b7280"
BG = "#f4f5f7"
CARD = "#ffffff"


# A line is treated as part of a table if it contains a pipe character. A
# "table segment" is a run of two or more consecutive pipe lines. This lets the
# AI (or a human editing a draft) drop a Markdown-style pipe table anywhere in
# the plain-text body and have it render as a real, branded HTML table.
_SEP_CELL = re.compile(r":?-{2,}:?$")


def _is_table_line(line: str) -> bool:
    return "|" in line and line.strip() != ""


def _split_cells(line: str) -> list:
    """Split one pipe-delimited row into stripped cell strings, tolerating
    optional leading/trailing pipes (| a | b | and a | b both work)."""
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [c.strip() for c in inner.split("|")]


def _is_separator_row(cells: list) -> bool:
    """True for a Markdown separator row like | --- | :--: |."""
    return bool(cells) and all(_SEP_CELL.fullmatch(c or "") for c in cells)


def _render_table(lines: list) -> str:
    """Render a run of pipe lines as a branded HTML table. All cell content is
    HTML-escaped, so nothing the model writes can break out of a cell."""
    rows = [_split_cells(ln) for ln in lines if ln.strip()]
    if not rows:
        return ""

    # Detect the header: either the row before a --- separator, or the first row.
    header, body = rows[0], rows[1:]
    if len(rows) >= 2 and _is_separator_row(rows[1]):
        body = rows[2:]
    body = [r for r in body if not _is_separator_row(r)]

    ncols = max(len(header), *(len(r) for r in body)) if body else len(header)

    def _cells(cells, tag, style):
        out = []
        for i in range(ncols):
            val = cells[i] if i < len(cells) else ""
            out.append(f'<{tag} style="{style}">{html.escape(val)}</{tag}>')
        return "".join(out)

    th_style = (
        f"padding:10px 14px;text-align:left;font-size:13px;font-weight:600;"
        f"color:#ffffff;background:{BRAND};border:1px solid {BRAND};"
    )
    td_style = (
        f"padding:10px 14px;text-align:left;font-size:14px;color:{INK};"
        f"border:1px solid #e6e8eb;vertical-align:top;"
    )
    td_style_alt = td_style + "background:#faf7f8;"

    body_html = ""
    for idx, r in enumerate(body):
        style = td_style_alt if idx % 2 else td_style
        body_html += f"<tr>{_cells(r, 'td', style)}</tr>"

    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" '
        'style="border-collapse:collapse;width:100%;margin:4px 0 20px;">'
        f"<thead><tr>{_cells(header, 'th', th_style)}</tr></thead>"
        f"<tbody>{body_html}</tbody>"
        "</table>"
    )


def _render_text(text: str) -> str:
    """Convert plain text (blank-line-separated paragraphs, single newlines as
    soft breaks) into safe, escaped HTML paragraphs."""
    blocks = re.split(r"\n\s*\n", text)
    html_blocks = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        safe = html.escape(block).replace("\n", "<br>")
        html_blocks.append(
            f'<p style="margin:0 0 16px;color:{INK};font-size:15px;'
            f'line-height:1.6;">{safe}</p>'
        )
    return "\n".join(html_blocks)


def _paragraphs_to_html(text: str) -> str:
    """Convert a plain-text body into safe HTML. Ordinary text becomes escaped
    paragraphs; any run of two or more consecutive pipe lines is rendered as a
    branded HTML table. All content is HTML-escaped, so nothing the model writes
    can break the layout or inject markup."""
    text = (text or "").strip()
    if not text:
        return ""

    # Normalise Windows / Mac newlines.
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Walk the lines, grouping consecutive pipe lines into table segments and
    # everything else into text segments, preserving order.
    segments = []  # list of ("table"|"text", [lines])
    for line in text.split("\n"):
        kind = "table" if _is_table_line(line) else "text"
        if segments and segments[-1][0] == kind:
            segments[-1][1].append(line)
        else:
            segments.append((kind, [line]))

    html_parts = []
    for kind, lines in segments:
        if kind == "table" and sum(1 for ln in lines if ln.strip()) >= 2:
            # A genuine table needs at least two pipe rows; a lone pipe line
            # (e.g. "call us | email us") stays ordinary text.
            html_parts.append(_render_table(lines))
        else:
            chunk = _render_text("\n".join(lines))
            if chunk:
                html_parts.append(chunk)
    return "\n".join(html_parts)


def wrap_html(
    body_text: str,
    *,
    preheader: str = "",
    cta_label: str = "",
    cta_url: str = "",
    attachments_note: str = "",
) -> str:
    """Return a full HTML document for `body_text`.

    Args:
        body_text:        the AI-written plain-text message.
        preheader:        hidden inbox-preview snippet.
        cta_label/cta_url: optional call-to-action button.
        attachments_note: optional line telling the reader what's attached
                          (e.g. "Attached: Nxvora Pricing Guide").
    """
    company = _company_name()
    body_html = _paragraphs_to_html(body_text)

    cta_html = ""
    if cta_label and cta_url:
        safe_label = html.escape(cta_label)
        safe_url = html.escape(cta_url, quote=True)
        cta_html = f"""
        <table role="presentation" cellpadding="0" cellspacing="0" style="margin:8px 0 20px;">
          <tr><td style="border-radius:8px;background:{BRAND};">
            <a href="{safe_url}" target="_blank"
               style="display:inline-block;padding:12px 26px;font-size:14px;font-weight:600;
                      color:#ffffff;text-decoration:none;border-radius:8px;">{safe_label}</a>
          </td></tr>
        </table>"""

    attach_html = ""
    if attachments_note:
        attach_html = f"""
        <div style="margin:4px 0 18px;padding:12px 14px;background:#faf1f3;border-left:3px solid {BRAND};
                    border-radius:6px;font-size:13px;color:{INK};">
          📎 {html.escape(attachments_note)}
        </div>"""

    preheader_html = ""
    if preheader:
        preheader_html = (
            f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;">'
            f'{html.escape(preheader)}</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(company)}</title>
</head>
<body style="margin:0;padding:0;background:{BG};">
{preheader_html}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG};padding:24px 0;">
  <tr><td align="center">
    <table role="presentation" width="600" cellpadding="0" cellspacing="0"
           style="width:600px;max-width:92%;background:{CARD};border-radius:14px;overflow:hidden;
                  box-shadow:0 1px 4px rgba(16,24,40,0.06);">
      <!-- header -->
      <tr><td style="background:{BRAND};padding:22px 32px;">
        <span style="font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:20px;font-weight:700;
                     letter-spacing:0.3px;color:#ffffff;">{html.escape(company)}</span>
      </td></tr>
      <!-- body -->
      <tr><td style="padding:30px 32px 8px;font-family:Segoe UI,Helvetica,Arial,sans-serif;">
        {body_html}
        {attach_html}
        {cta_html}
      </td></tr>
      <!-- footer -->
      <tr><td style="padding:20px 32px 28px;border-top:1px solid #eef0f2;
                     font-family:Segoe UI,Helvetica,Arial,sans-serif;">
        <p style="margin:0;color:{MUTED};font-size:12px;line-height:1.6;">
          {html.escape(company)} Technologies &nbsp;·&nbsp; hello@nxvora.com &nbsp;·&nbsp;
          <a href="https://www.nxvora.com" style="color:{BRAND};text-decoration:none;">www.nxvora.com</a><br>
          This message was sent by the {html.escape(company)} AI Sales Assistant.
        </p>
      </td></tr>
    </table>
  </td></tr>
</table>
</body>
</html>"""

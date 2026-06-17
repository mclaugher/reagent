import re
from datetime import date
from pathlib import Path
import markdown as md
from reagent.config import OFFERS_DIR


_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  body {{ font-family: Georgia, serif; max-width: 800px; margin: 40px auto; padding: 0 20px; color: #222; line-height: 1.6; }}
  h1 {{ font-size: 1.8rem; border-bottom: 2px solid #333; padding-bottom: 8px; }}
  h2 {{ font-size: 1.3rem; margin-top: 2rem; color: #444; }}
  h3 {{ font-size: 1.1rem; }}
  table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; }}
  th, td {{ border: 1px solid #ccc; padding: 8px 12px; text-align: left; }}
  th {{ background: #f5f5f5; font-weight: bold; }}
  .meta {{ color: #666; font-size: 0.9rem; margin-bottom: 2rem; }}
  .highlight {{ background: #fffbe6; border-left: 4px solid #f0c040; padding: 8px 16px; margin: 1rem 0; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def _slug(address: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", address.lower()).strip("-")


def save_offer_docs(address: str, markdown_content: str) -> tuple[Path, Path]:
    today = date.today().isoformat()
    slug = _slug(address)
    base_name = f"{slug}-{today}"

    md_path = OFFERS_DIR / f"{base_name}.md"
    html_path = OFFERS_DIR / f"{base_name}.html"

    md_path.write_text(markdown_content, encoding="utf-8")

    body = md.markdown(markdown_content, extensions=["tables", "fenced_code"])
    title = f"Offer — {address} — {today}"
    html_path.write_text(_HTML_TEMPLATE.format(title=title, body=body), encoding="utf-8")

    return md_path, html_path

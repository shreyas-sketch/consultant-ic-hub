"""Fitting a one-page sheet onto one page: no imports, so the PDF check script can use it without the app."""

# Tighter and tighter, for a one-page sheet that runs over (services/pdf.render_document tries them in order).
TIGHT = [
    ".onepage p{font-size:9.8pt;line-height:1.5}.onepage .card{padding:7pt 10pt;margin-bottom:6pt}.onepage .sec{margin-bottom:10pt}"
    ".onepage .quote{font-size:12.5pt}.onepage .level{padding:6pt 9pt}.onepage .level .fee{font-size:14pt}.onepage .op-head{margin-bottom:9pt;padding-bottom:8pt}"
    ".onepage .pull{font-size:15pt;margin:8pt 0;padding:8pt 0}.onepage .lede{font-size:12.5pt}",
    ".onepage p{font-size:9.1pt;line-height:1.42}.onepage .sec>h2{font-size:12.5pt;margin-bottom:4pt}.onepage .card h3{font-size:11pt}.onepage .short{font-size:8.2pt}"
    ".onepage .level .gets{font-size:8pt}.onepage .quote{font-size:11.5pt}.onepage .op-head .who{font-size:19pt}",
    ".onepage p{font-size:8.5pt;line-height:1.36}.onepage .card{padding:5pt 8pt;margin-bottom:4pt}.onepage .sec{margin-bottom:6pt}.onepage .levels{gap:6pt}"
    ".onepage .pull{font-size:13pt}.onepage .lede{font-size:11pt}",
]


def onepage_probe(full_html: str):
    """The document's one-page sheet alone (with the same styles), to check it fits; None if it has none."""
    i = full_html.find('<section class="doc sheet onepage">')
    if i < 0:
        return None
    j = full_html.find("</section>", i)
    head = full_html[:full_html.find("<body>") + 6]
    return head + full_html[i:j + 10] + "</body></html>"

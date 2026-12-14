"""A page that promises to be one page is made smaller until it fits; nothing else changes."""
from app.domain.event.render_fit import fit_pages, scaled_css

CSS = "<html><style>@page a { margin: 10pt; } body { font-size: 10pt; } .x, h2 { font-size: 20pt; border: 1pt solid; } .y { color: red; } @media screen { .x { font-size: 9pt; } }</style><body>"


def test_rules_are_scaled_for_the_section_only():
    css = scaled_css(CSS.split("<style>")[1].split("</style>")[0], 0.9, "fit90")
    assert ".fit90{ font-size: 9.00pt;" in css and ".fit90 .x, .fit90 h2{ font-size: 18.00pt; border: 1pt solid;" in css
    assert "red" not in css and "@" not in css and "margin" not in css


def test_only_the_section_that_runs_over_shrinks_and_only_as_far_as_it_must():
    doc = CSS + '<section class="doc sheet onepage big">A</section><section class="doc sheet">B</section><section class="doc sheet fit">C</section></body></html>'
    out = fit_pages(doc, lambda h: 2 if ">A<" in h and "fit85" not in h else 1)
    assert '<section class="doc sheet fit85 onepage big">A</section>' in out
    assert '<section class="doc sheet">B</section><section class="doc sheet fit">C</section>' in out and "fit90" not in out
    assert fit_pages(doc, lambda h: 1) == doc
    long = fit_pages(doc, lambda h: 2 if ">C<" in h else 1)
    assert '<section class="doc sheet fit">C</section>' in long            # too long at a readable size: kept at its own size, running on


def test_a_rule_that_starts_at_the_section_itself_still_applies():
    assert ".onepage.fit90 p" in scaled_css(".onepage p { font-size: 10pt; }", 0.9, "fit90")

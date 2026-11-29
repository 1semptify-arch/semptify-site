#!/usr/bin/env python3
"""Plain-python tests for the build-time citation linker."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from citations import link_citations  # noqa: E402


def expect_links() -> None:
    cases = [
        ("Minn. Stat. § 504B.211", "https://www.revisor.mn.gov/statutes/cite/504B.211"),
        ("Minnesota Statutes § 504B.161", "https://www.revisor.mn.gov/statutes/cite/504B.161"),
        ("42 U.S.C. § 1437f", "https://uscode.house.gov/us/usc/t42/s1437f/"),
        ("24 C.F.R. § 982.401", "https://www.ecfr.gov/current/title-24/section-982.401"),
        ("24 C.F.R. Part 103", "https://www.ecfr.gov/current/title-24/part-103"),
        ("IRS Publication 527", "https://www.irs.gov/publications/p527"),
    ]
    for source, url in cases:
        output, counts, _ = link_citations(f"<p>{source}</p>")
        assert url in output, (source, output)
        assert 'class="cite"' in output, (source, output)
        assert 'rel="noopener"' in output, (source, output)
        assert counts["linked"] == 1, (source, counts)


def expect_plain() -> None:
    source = "HUD FHEO Notice 2020-01 and Fritz v. Warthen, 298 Minn. 54 remain plain."
    output, counts, examples = link_citations(f"<p>{source}</p>")
    assert source in output
    assert 'class="cite"' not in output
    assert counts["linked"] == 0
    assert counts["unlinked"] >= 1


def expect_anchor_untouched() -> None:
    source = '<p><a href="/already/">Minn. Stat. § 504B.211</a></p>'
    output, counts, _ = link_citations(source)
    assert output == source
    assert counts["linked"] == 0


def expect_script_style_attribute_untouched() -> None:
    source = (
        '<div data-note="42 U.S.C. § 1437f"></div>'
        '<script>var x = "24 C.F.R. § 982.401";</script>'
        '<style>/* Minn. Stat. § 504B.211 */</style>'
    )
    output, counts, _ = link_citations(source)
    assert output == source
    assert counts["linked"] == 0


def main() -> int:
    expect_links()
    expect_plain()
    expect_anchor_untouched()
    expect_script_style_attribute_untouched()
    print("citation linker tests: 10 assertions PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

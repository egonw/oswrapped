"""Small helpers shared by the sources: DOIs, licences, titles and dates,
and the accounts added by hand in accounts.txt. No web access."""

import re

from web import ROOT


def bare_doi(doi):
    """A DOI without https://doi.org/, in lower case."""
    return (doi or "").replace("https://doi.org/", "").lower()


def zenodo_doi(url):
    """The DOI of a Zenodo record from its address (zenodo.org/records/123), else None."""
    m = re.search(r"zenodo\.org/records?/(\d+)", url or "")
    return f"10.5281/zenodo.{m.group(1)}" if m else None


def url_doi(url):
    """The DOI in a doi.org address or a Zenodo record address, else None."""
    m = re.search(r"doi\.org/(10\.\S+)", url or "", re.I)
    return bare_doi(m.group(1)) if m else zenodo_doi(url)


def norm_title(title):
    """A title in lower case with only letters, digits and single spaces, to compare titles."""
    return re.sub(r"\W+", " ", (title or "").lower()).strip()


def iso_year(ts):
    """The year of an ISO 8601 date or time, or None."""
    return int(ts[:4]) if ts else None


def licence_id(value):
    """A licence as a short lower-case id (cc-by-4.0, cc-by-sa-3.0-de, cc0-1.0,
    pdm, ...), from a Creative Commons or SPDX URL or an id; None when not given."""
    s = (value or "").strip()
    if not s:
        return None
    m = re.search(r"creativecommons\.org/(licenses|publicdomain)/([a-z-]+)(?:/([0-9.]+))?(?:/([a-z]{2})(?=/|$))?", s, re.I)
    if m:
        kind, ver, port = m.group(2).lower(), m.group(3), m.group(4)
        if m.group(1).lower() == "publicdomain":
            return "cc0-1.0" if kind == "zero" else "pdm"
        return "-".join(x for x in ("cc", kind, ver, port and port.lower()) if x)
    m = re.search(r"spdx\.org/licenses/([\w.+-]+)", s, re.I) or \
        re.search(r"opensource\.org/licenses?/([\w.+-]+)", s, re.I)
    if m:
        return re.sub(r"\.(html?|php)$", "", m.group(1).lower())
    m = re.search(r"gnu\.org/licenses/((?:a|l)?gpl|fdl)-([0-9.]+)", s, re.I)
    if m:
        return f"{'g' if m.group(1).lower() == 'fdl' else ''}{m.group(1).lower()}-{m.group(2).rstrip('.')}"
    if re.search(r"apache\.org/licenses/LICENSE-2\.0", s, re.I):
        return "apache-2.0"
    if "proprietary" in s.lower() or re.search(r"rightsstatements\.org/vocab/InC", s, re.I):
        return "in-copyright" if "rightsstatements" in s.lower() else "proprietary"
    return s.lower()


OPEN_DATA_LICENCE = re.compile(r"^(cc0|cc-zero|cc-by(-sa)?(-[0-9.]+)?(-[a-z]+)?$|odc-(by|odbl|pddl)|pddl|other-open$)", re.I)


def is_open_data_licence(licence):
    """CC0, CC BY, CC BY-SA, Open Data Commons, PDDL and Zenodo's "other (open)"; not NC or ND."""
    return bool(licence and OPEN_DATA_LICENCE.match(licence))


# A learning resource counts as open with CC0, CC BY, CC BY-SA or public domain,
# as datasets do (is_open_data_licence), the Public Domain Mark, and the free and
# open source licences that teaching code and texts come with (as free as CC BY
# or CC BY-SA): MIT, BSD, Apache, MPL, the GPL family and the GNU FDL.
OPEN_SOURCE_LICENCE = re.compile(r"^(mit|0bsd|unlicense|bsd-[23]-clause|apache-2\.0|mpl-2\.0|"
                                 r"(a|l)?gpl-[23]\.[01](-only|-or-later)?|gfdl-1\.[23](-only|-or-later)?)$", re.I)


def is_open_learning_licence(licence):
    """CC0, CC BY, CC BY-SA, public domain, the other open data licences and free
    and open source licences; not NC or ND."""
    return bool(licence) and (is_open_data_licence(licence) or licence in ("pdm", "public-domain")
                              or bool(OPEN_SOURCE_LICENCE.match(licence)))


def manual_accounts(orcid):
    """Profile addresses for an ORCID in accounts.txt (ORCID, then address)."""
    path = ROOT / "accounts.txt"
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2 and parts[0].replace("https://orcid.org/", "") == orcid:
            out.extend(parts[1:])
    return out

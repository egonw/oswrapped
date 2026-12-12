"""XTools: the number of edits of a user on a wiki in a year.

Used for panel 7: edits to Wikidata and the Wikipedias in the year. When
XTools gives no exact number, wikimedia.py counts the edits itself.

API: https://xtools.wmcloud.org/api/user/simple_editcount/{host}/{user}/all/{from}/{to}
"""

from urllib.parse import quote

from web import cli, get_json


def edit_count(host, user, year):
    """The edits (live and deleted) of the user on the wiki in the year, or
    None when XTools gives only an approximate number or none."""
    x = get_json(f"https://xtools.wmcloud.org/api/user/simple_editcount/{host}/"
                 f"{quote(user)}/all/{year}-01-01/{year}-12-31")
    if x and x.get("live_edit_count") is not None and not x.get("approximate"):
        return x["live_edit_count"] + (x.get("deleted_edit_count") or 0)
    return None


if __name__ == "__main__":
    cli(edit_count, "HOST USER YEAR")

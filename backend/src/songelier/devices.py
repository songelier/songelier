"""What to call a browser, from how it describes itself."""

# The first that fits: most browsers also claim to be Chrome, or Safari.
_BROWSERS = (
    ("Edg", "Edge"),
    ("OPR/", "Opera"),
    ("SamsungBrowser/", "Samsung Internet"),
    ("Firefox/", "Firefox"),
    ("FxiOS/", "Firefox"),
    ("CriOS/", "Chrome"),
    ("Chrome/", "Chrome"),
    ("Safari/", "Safari"),
)
# An iPad's Safari says that it is a Mac.
_SYSTEMS = (
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("Windows", "Windows"),
    ("CrOS", "Chromebook"),
    ("Macintosh", "Mac"),
    ("Linux", "Linux"),
)


def describe(user_agent: str | None) -> str:
    """Such as "Safari on iPhone", for people to recognise. It only says what
    the browser claims."""

    def find(names: tuple[tuple[str, str], ...], unknown: str) -> str:
        return next((n for mark, n in names if mark in (user_agent or "")), unknown)

    browser = find(_BROWSERS, "Unknown browser")
    system = find(_SYSTEMS, "")
    return f"{browser} on {system}" if system else browser

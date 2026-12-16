"""The file name of a rendered page image: the one place that builds it.

The render child writes page images under this name and the server finds them
by it (runner.page_file, the page route). It lives apart from the render child
because the server imports no child module (test_the_runner_imports_no_parser);
it imports nothing but the standard library.
"""


def page_name(n: int) -> str:
    """The file name of the image of page n, built from a whole number from 1 on only."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        msg = "page number must be a whole number from 1 on"
        raise ValueError(msg)
    return f"page-{n}.png"

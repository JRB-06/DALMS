from dalms.browser import open_page


def test_open_page_returns_title_from_real_chromium() -> None:
    url = "data:text/html,<title>DALMS browser check</title><h1>ready</h1>"

    assert open_page(url) == "DALMS browser check"

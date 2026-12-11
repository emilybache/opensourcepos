from pathlib import Path

from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.remote.webdriver import WebDriver

WINDOW_SIZE = "1920,1080"


def setup(base_url: str) -> WebDriver:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument(f"--window-size={WINDOW_SIZE}")
    driver = webdriver.Edge(options=options)
    driver.get(base_url + "/login")
    return driver


def close(driver: WebDriver) -> None:
    driver.quit()


def print_html_page(driver: WebDriver, name: str) -> None:
    Path(f"{name}_page.html").write_text(driver.page_source, encoding="utf-8")

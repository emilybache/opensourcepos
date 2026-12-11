from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions
from selenium.webdriver.support.wait import WebDriverWait

WINDOW_SIZE = "1920,1080"
PAGE_LOAD_TIMEOUT_SECONDS = 30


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
    # html2ascii reads the file in the platform's encoding (cp1252 on Windows). Character
    # references keep the file ASCII, so any non-ASCII characters print correctly everywhere.
    Path(f"{name}_page.html").write_text(
        driver.page_source, encoding="ascii", errors="xmlcharrefreplace"
    )


def log_in(driver: WebDriver, username: str, password: str) -> None:
    driver.find_element(By.ID, "input-username").send_keys(username)
    driver.find_element(By.ID, "input-password").send_keys(password)
    submit = driver.find_element(By.ID, "submit-button")
    submit.click()
    wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT_SECONDS)
    wait.until(expected_conditions.staleness_of(submit))
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

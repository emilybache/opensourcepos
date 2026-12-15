from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.edge.options import Options
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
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


def wait_for_next_page(driver: WebDriver, element_on_old_page: WebElement) -> None:
    wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT_SECONDS)
    wait.until(expected_conditions.staleness_of(element_on_old_page))
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")


def log_in(driver: WebDriver, username: str, password: str) -> None:
    driver.find_element(By.ID, "input-username").send_keys(username)
    driver.find_element(By.ID, "input-password").send_keys(password)
    submit = driver.find_element(By.ID, "submit-button")
    submit.click()
    wait_for_next_page(driver, submit)


def open_module(driver: WebDriver, name: str) -> None:
    link = driver.find_element(By.LINK_TEXT, name)
    link.click()
    wait_for_next_page(driver, link)


def scan_item(driver: WebDriver, item_number: str) -> None:
    item_field = driver.find_element(By.ID, "item")
    item_field.clear()
    item_field.send_keys(item_number + Keys.ENTER)
    wait_for_next_page(driver, item_field)


def add_payment(driver: WebDriver, amount: str) -> None:
    amount_field = driver.find_element(By.ID, "amount_tendered")
    amount_field.clear()
    amount_field.send_keys(amount)
    button = driver.find_element(By.ID, "add_payment_button")
    button.click()
    wait_for_next_page(driver, button)


def complete_sale(driver: WebDriver) -> None:
    button = driver.find_element(By.ID, "finish_sale_button")
    button.click()
    wait_for_next_page(driver, button)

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

# The browser, kept here so use cases can call steps without passing it around: one test drives
# one browser per process.
driver: WebDriver | None = None
# The item number for each item name in the test's starting data, so use cases can name items.
item_numbers: dict[str, str] = {}


def setup(base_url: str, item_numbers_by_name: dict[str, str]) -> None:
    global driver, item_numbers
    item_numbers = item_numbers_by_name
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument(f"--window-size={WINDOW_SIZE}")
    driver = webdriver.Edge(options=options)
    driver.get(base_url + "/login")


def is_open() -> bool:
    return driver is not None


def close() -> None:
    driver.quit()


def print_page(name: str) -> None:
    # html2ascii reads the file in the platform's encoding (cp1252 on Windows). Character
    # references keep the file ASCII, so any non-ASCII characters print correctly everywhere.
    Path(f"{name}_page.html").write_text(
        driver.page_source, encoding="ascii", errors="xmlcharrefreplace"
    )


def _wait_for_next_page(element_on_old_page: WebElement) -> None:
    wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT_SECONDS)
    wait.until(expected_conditions.staleness_of(element_on_old_page))
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")


def _choose_from_menu(select_id: str, option_text: str) -> None:
    # bootstrap-select hides the <select> and shows a button and a list, which is what a user clicks.
    driver.find_element(By.CSS_SELECTOR, f'button[data-id="{select_id}"]').click()
    option = driver.find_element(
        By.XPATH,
        f"//select[@id='{select_id}']/parent::div"
        f"//ul//a[normalize-space(.)='{option_text}']",
    )
    option.click()


def log_in(username: str, password: str) -> None:
    driver.find_element(By.ID, "input-username").send_keys(username)
    driver.find_element(By.ID, "input-password").send_keys(password)
    submit = driver.find_element(By.ID, "submit-button")
    submit.click()
    _wait_for_next_page(submit)


def open_module(name: str) -> None:
    link = driver.find_element(By.LINK_TEXT, name)
    link.click()
    _wait_for_next_page(link)


def _item_number(name: str) -> str:
    if name not in item_numbers:
        raise KeyError(f"No item named '{name}' in the starting data; known: {sorted(item_numbers)}")
    return item_numbers[name]


def scan_item(name: str) -> None:
    item_field = driver.find_element(By.ID, "item")
    item_field.clear()
    item_field.send_keys(_item_number(name) + Keys.ENTER)
    _wait_for_next_page(item_field)


def change_quantity(name: str, quantity: str) -> None:
    # Register lines show the item number in their own cell, which identifies a line exactly where
    # a name could be part of another item's name.
    quantity_field = driver.find_element(
        By.XPATH,
        f"//table[@id='register']//tr[td[2][normalize-space(.)='{_item_number(name)}']]"
        "//input[@name='quantity']",
    )
    # Not clear(): it fires a change event, and the register submits the line on every change.
    # Clicking selects the old value, as it does for a cashier, so typing replaces it.
    quantity_field.click()
    quantity_field.send_keys(quantity + Keys.ENTER)
    _wait_for_next_page(quantity_field)


def pay_by_debit_card(amount: str, reference_code: str) -> None:
    add_payment(amount, payment_type="Debit Card", reference_code=reference_code)


def pay_by_credit_card(amount: str, reference_code: str) -> None:
    add_payment(amount, payment_type="Credit Card", reference_code=reference_code)


def add_payment(
    amount: str, payment_type: str | None = None, reference_code: str | None = None
) -> None:
    if payment_type is not None:
        _choose_from_menu("payment_types", payment_type)
    amount_field = driver.find_element(By.ID, "amount_tendered")
    amount_field.clear()
    amount_field.send_keys(amount)
    if reference_code is not None:
        driver.find_element(By.ID, "reference_code").send_keys(reference_code)
    button = driver.find_element(By.ID, "add_payment_button")
    button.click()
    _wait_for_next_page(button)


def complete_sale() -> None:
    button = driver.find_element(By.ID, "finish_sale_button")
    button.click()
    _wait_for_next_page(button)

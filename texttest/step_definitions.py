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


def search_item(text: str) -> None:
    _type_search(driver.find_element(By.ID, "item"), text)


def select_customer(name: str) -> None:
    _type_search(driver.find_element(By.ID, "customer"), name)
    choose_suggestion(name)


def _type_search(search_field: WebElement, text: str) -> None:
    # Clicking clears the field's "Start typing" prompt, as it does for a cashier.
    search_field.click()
    search_field.send_keys(text)
    wait = WebDriverWait(driver, PAGE_LOAD_TIMEOUT_SECONDS)
    # Each search box has its own suggestion list, so wait for any of them, not the first.
    wait.until(
        expected_conditions.visibility_of_any_elements_located(
            (By.CSS_SELECTOR, "ul.ui-autocomplete")
        )
    )
    # jQuery UI tells screen readers how many suggestions there are ("2 results are available")
    # a moment after showing them, so wait for that too: it is part of what the page says.
    wait.until(lambda d: _screen_reader_announcement() != "")


def _screen_reader_announcement() -> str:
    # textContent, because Selenium's .text is empty for elements hidden from sight.
    return "".join(
        region.get_attribute("textContent").strip()
        for region in driver.find_elements(By.CSS_SELECTOR, "div[role='status']")
    )


def choose_suggestion(text: str) -> None:
    # Choosing an item or a customer submits a form, and the register comes back with it added.
    register = driver.find_element(By.ID, "register")
    suggestion = driver.find_element(
        By.XPATH,
        "//ul[contains(@class, 'ui-autocomplete')]"
        f"/li[contains(@class, 'ui-menu-item')][normalize-space(.)='{text}']",
    )
    suggestion.click()
    _wait_for_next_page(register)


def _register_line(name: str) -> WebElement:
    # Register lines show the item number in their own cell, which identifies a line exactly where
    # a name could be part of another item's name.
    return driver.find_element(
        By.XPATH,
        f"//table[@id='register']//tr[td[2][normalize-space(.)='{_item_number(name)}']]",
    )


def _edit_line_field(name: str, field_name: str, value: str) -> None:
    field = _register_line(name).find_element(By.CSS_SELECTOR, f"input[name='{field_name}']")
    # Not clear(): it fires a change event, and the register submits the line on every change.
    # Clicking selects the old value, as it does for a cashier, so typing replaces it.
    field.click()
    field.send_keys(value + Keys.ENTER)
    _wait_for_next_page(field)


def change_quantity(name: str, quantity: str) -> None:
    _edit_line_field(name, "quantity", quantity)


def change_price(name: str, price: str) -> None:
    _edit_line_field(name, "price", price)


def set_discount(name: str, amount: str) -> None:
    _edit_line_field(name, "discount", amount)


def switch_discount_to_fixed(name: str) -> None:
    # bootstrap-toggle hides the line's checkbox behind a "%" / "$" switch, which is what a
    # cashier clicks. Every line's checkbox has the same id, so look only inside this line.
    switch = _register_line(name).find_element(By.CSS_SELECTOR, "div.toggle")
    if "off" not in switch.get_attribute("class").split():
        raise AssertionError(f"The discount on '{name}' is already a fixed amount")
    switch.click()
    _wait_for_next_page(switch)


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

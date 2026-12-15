from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Beans 250g")
scan_item("Coffee Beans 250g")
scan_item("Tea Towel")
pay_by_debit_card("20.00", reference_code="TXN4821")
print_page("register")
complete_sale()
print_page("receipt")

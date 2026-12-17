from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Beans 250g")
scan_item("Coffee Mug")
scan_item("Tea Towel")
add_payment("10.00")
print_page("part_paid")
pay_by_credit_card("14.50", reference_code="CC7719")
print_page("register")
complete_sale()
print_page("receipt")

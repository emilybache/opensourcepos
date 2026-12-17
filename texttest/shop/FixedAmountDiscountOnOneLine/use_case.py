from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Beans 250g")
switch_discount_to_fixed("Coffee Beans 250g")
set_discount("Coffee Beans 250g", "1.00")
add_payment("7.00")
print_page("register")
complete_sale()
print_page("receipt")

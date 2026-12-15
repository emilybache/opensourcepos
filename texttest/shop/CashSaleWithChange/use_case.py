from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Beans 250g")
add_payment("10.00")
print_page("register")
complete_sale()
print_page("receipt")

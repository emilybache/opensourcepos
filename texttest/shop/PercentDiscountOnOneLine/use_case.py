from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Beans 250g")
scan_item("Coffee Mug")
set_discount("Coffee Mug", "10")
add_payment("19.25")
print_page("register")
complete_sale()
print_page("receipt")

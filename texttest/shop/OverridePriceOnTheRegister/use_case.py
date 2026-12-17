from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Mug")
change_price("Coffee Mug", "10.00")
add_payment("10.00")
print_page("register")
complete_sale()
print_page("receipt")

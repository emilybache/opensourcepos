from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Tea Towel")
change_quantity("Tea Towel", "3")
add_payment("12.00")
print_page("register")
complete_sale()
print_page("receipt")

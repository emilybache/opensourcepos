from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Gift Set")
add_payment("18.45")
print_page("register")
complete_sale()
print_page("receipt")

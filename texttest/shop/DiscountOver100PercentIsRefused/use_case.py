from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("Coffee Mug")
set_discount("Coffee Mug", "150")
print_page("register")

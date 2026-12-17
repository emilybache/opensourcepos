from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
select_customer("Bella Baker")
scan_item("Coffee Beans 250g")
add_payment("8.00")
print_page("register")
complete_sale()
print_page("receipt")

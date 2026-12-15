from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
scan_item("1001")
scan_item("1001")
scan_item("1003")
add_payment("20.00", payment_type="Debit Card", reference_code="TXN4821")
print_page("register")
complete_sale()
print_page("receipt")

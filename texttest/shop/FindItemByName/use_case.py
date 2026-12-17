from step_definitions import *

log_in("admin", "pointofsale")
open_module("Sales")
search_item("coffee")
print_page("suggestions")
choose_suggestion("Coffee Mug")
add_payment("12.50")
print_page("register")
complete_sale()
print_page("receipt")

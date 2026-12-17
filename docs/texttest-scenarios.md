# TextTest scenarios: selling items and giving the customer a receipt

This document lists the acceptance-test scenarios planned for the TextTest suite in `texttest/`.
They are written for someone who works a till with OSPOS: each scenario is something a cashier or
shop manager would recognise, in the words on the screen. Scenarios marked "automated" are in the suite; the rest
are still to do. See
[texttest-plan.md](texttest-plan.md) for how the suite runs.

Each scenario becomes one TextTest test: one use case (`use_case.py`), starting from known shop
data, with its printed pages approved by a person. The test name is the heading in `code`.

Priorities:

- **P1**: the first batch. The everyday till flow and the receipt the customer takes away.
- **P2**: common variations that a shop relies on.
- **P3**: less common, or needing settings changed in Office › Configuration first.

## The shop used in the tests

A fresh OSPOS database has an administrator (`admin`, shown on receipts as "John D"), one stock
location (`stock`), the default company details (address "123 Nowhere street", phone
"555-555-5555", return policy "Test") and **no items, customers, gift cards or taxes**. So the
sales tests need data loaded first. Below is the cast the scenarios draw on. Prices are chosen so
a reader can check every receipt with mental arithmetic.

This is a plan, not the data files. Each row is defined only once a test uses it, and where it is
defined follows one rule: **data most tests in the `shop` suite use goes in the suite's folder;
data only one test uses goes in that test's folder.** So the common items will end up at suite
level, while the gift cards, the item kit and probably the customers belong to the few tests about
them. Today `texttest/shop/` holds Coffee Beans 250g, Coffee Mug and Tea Towel, with their stock:
each is used by at least two shop tests. Bella Baker is in `SaleForNamedCustomer/`, the only test
with a customer so far, and the Coffee Gift Set is in `SellItemKit/`. See step 5.2 of [texttest-plan.md](texttest-plan.md) for how a test's
rows are added to the suite's.

**Items**

| Item number | Name | Price | In stock | Reorder level | Notes |
|---|---|---|---|---|---|
| 1001 | Coffee Beans 250g | 8.00 | 20 | 5 | |
| 1002 | Coffee Mug | 12.50 | 3 | 2 | low stock on purpose |
| 1003 | Tea Towel | 4.00 | 50 | 10 | |
| 2001 | Gift Wrapping | 2.00 | – | – | a service: stock not tracked |

**Item kit**: `Coffee Gift Set`, number 3001 on its label, = 1 × Coffee Beans 250g + 1 × Coffee Mug, with a 10% kit
discount.

**Customers**

| Name | Company | Email | Standing discount |
|---|---|---|---|
| Bella Baker | | bella@example.com | none |
| Carl Carpenter | Carpenter & Co | | 10% |

**Gift cards**: card `1` worth 25.00 and card `2` worth 0.00 (used up), neither tied to a customer.

**Taxes**: none, as in a fresh install, so totals equal subtotals. Tax scenarios (section 9) add a
tax first.

**Sales history**: none. The few scenarios that need an earlier sale (returns by receipt number,
reprinting, editing) add one, described as "History" in the scenario: Bella Baker bought 2 × Coffee
Beans 250g for 16.00 cash yesterday, receipt **POS 1**.

The data is loaded straight into each test's database with dbtext, not typed into the Items and
Customers forms, which would make every test slow and about something other than its scenario.

## 1. Selling and the receipt (P1)

### `CashSaleWithChange` — P1, automated

- **Given** the shop above, logged in as admin, on the Sales Register.
- **When** the cashier scans `1001`, tenders 10.00 in Cash and completes the sale.
- **Then** the receipt shows: the company name, address and phone; "Sales Receipt" and the time;
  Sale ID POS 1; Employee John D; one line "Coffee Beans 250g, 8.00 × 1 = 8.00"; Total 8.00;
  Cash 10.00; Change Due 2.00; the return policy and the receipt barcode. The register is empty
  when the cashier goes back to it.

Automated and approved. Its results: `register_page` (the cart and the 10.00 cash payment, Amount
Due -2.00), `receipt_page`, `db_created` (the sale, its line, its payment with a cash
refund of 2.00, and an inventory movement of -1) and `db_updated` (Coffee Beans stock 20 → 19).

### `SeveralItemsPaidExactlyByDebitCard` — P1, automated

- **When** the cashier scans `1001` twice and `1003` once, then pays 20.00 by Debit Card with the
  card terminal's reference code `TXN4821`. (OSPOS requires a reference code for Debit Card and
  Credit Card payments: letters and digits, 3 to 20 characters by default.)
- **Then** the receipt shows Coffee Beans 250g with quantity 2 (16.00) and Tea Towel (4.00) on
  separate lines, Total 20.00, Debit Card 20.00 and Change Due 0.00.

Checks that scanning the same item twice adds to the quantity rather than adding a second line.

Automated and approved. The database results show the payment with its reference code, and stock going down by 2
and 1. **Known wrong output, approved as it is:** the receipt prints "Change Due -$0.00". OSPOS
computes the change as `amount_due * -1` (`Sales::postComplete()`), which is negative zero when the
payment is exact. If that is fixed, this test's `receipt_page` will change to "$0.00" and needs
approving again.

### `FindItemByName` — P1, automated

- **When** the cashier types "coffee" into *Find or Scan Item*, picks "Coffee Mug" from the
  suggestions, and pays 12.50 cash.
- **Then** the register showed both coffee items as suggestions, and told screen readers "2
  results are available" (checkpoint `suggestions_page`); the receipt shows Coffee Mug at 12.50.

Automated and approved. html2ascii prints the suggestion list after the page footer, since jQuery
UI adds it at the end of the page. Being the second test to use Coffee Mug, it moved Coffee Mug's
rows up to `shop/`.

### `ChangeQuantityOnTheRegister` — P1, automated

- **When** the cashier scans `1003`, changes its quantity on the register line to 3, and pays
  12.00 cash.
- **Then** the register line's total is 12.00 and the cart shows 3 items; the receipt shows
  3 × 4.00 = 12.00.

Automated and approved. html2ascii doesn't print the quantity box itself (it shows `=== ===`), so
the register page shows the change through the line total and "Quantity of 1 Items 3". The
database results show 3 sold and Tea Towel stock 50 → 47. Being the second test to use Tea Towel,
it moved Tea Towel's rows up to `shop/`. Like `SeveralItemsPaidExactlyByDebitCard`, its receipt has
the known "Change Due -$0.00".

### `RemoveLineBeforePaying` — P2

- **When** the cashier scans `1001` and `1002`, deletes the Coffee Mug line, and pays 8.00 cash.
- **Then** the receipt shows only Coffee Beans 250g, and the Coffee Mug stock is still 3.

### `UnknownItemNumber` — P2

- **When** the cashier scans `9999`.
- **Then** the register shows "Item add to Sale failed" and the cart stays empty.

## 2. Paying (P1–P2)

### `SplitPaymentCashAndCreditCard` — P1, automated

- **When** the cashier sells `1001`, `1002` and `1003` (total 24.50), adds a Cash payment of 10.00,
  then a Credit Card payment for the remaining 14.50 with reference code `CC7719`, and completes.
- **Then** after the first payment the register shows Amount Due 14.50 and *Add Payment* in place of
  *Complete* (checkpoint `part_paid_page`), and the receipt lists both payments, Total 24.50 and
  Change Due 0.00.

Automated and approved. The database results show
both payments (the card one with its reference code) and each item's stock down by 1. The receipt
has the known "Change Due -$0.00" (see `SeveralItemsPaidExactlyByDebitCard`).

### `PartPaymentLeavesAmountDue` — P2

- **When** the cashier sells `1002` (12.50) and adds only 5.00 Cash.
- **Then** the register shows Amount Due 7.50, the cash payment in the payments list, and no
  *Complete* button: the sale cannot be finished yet.

### `RemovePaymentAndPayAnotherWay` — P2

- **When** the cashier sells `1001`, adds 8.00 Cash, deletes that payment, then pays 8.00 by Credit
  Card.
- **Then** the receipt shows only the Credit Card payment.

### `PayByCheckForMoreThanTotal` — P2

- **When** the cashier sells `1003` (4.00) and takes a Check for 10.00.
- **Then** the receipt's last line reads "Check remainder 6.00" instead of "Change Due".

### `GiftCardCoversTheSale` — P2

- **When** the cashier sells `1002` (12.50) and pays with Gift Card, card number `1`.
- **Then** the register warns that card 1 has 12.50 left; the receipt shows the Gift Card payment of
  12.50 and "Gift Card Balance 12.50"; the Gift Cards list then shows card 1 worth 12.50.

### `GiftCardPlusCash` — P2

- **When** the cashier sells `1002` twice and `1001` (33.00), pays with gift card `1` (25.00), then
  8.00 Cash.
- **Then** the receipt shows both payments and Gift Card Balance 0.00.

### `UsedUpGiftCardIsRefused` — P2

- **When** the cashier tries to pay a sale with gift card `2`.
- **Then** the register shows an error that card 2 has no balance left, and no payment is added.

### `PayLaterNeedsCustomer` — P2

- **When** the cashier sells `1001`, chooses payment type *Due*, and adds 8.00 without selecting a
  customer.
- **Then** the register shows no *Complete* button (customer selection is labelled "Required for Due
  Payments"). After selecting Bella Baker it appears; completing gives a receipt naming Bella
  Baker with a Due payment of 8.00.

## 3. Customers (P1–P2)

### `SaleForNamedCustomer` — P1, automated

- **When** the cashier selects customer Bella Baker, sells `1001`, and pays 8.00 cash.
- **Then** the register shows Bella's name and email (checkpoint); the receipt shows
  "Customer: Bella Baker"; the receipt page offers *Send Receipt* because she has an email
  address (the test does not press it).

Automated and approved. Bella Baker is defined in this test's own folder (`ospos_people.table` and
`ospos_customers.table`; person 1 is the administrator). The register also shows an unticked
*Email Receipt* box: OSPOS ticks it as it was for the previous sale, and each test starts a new
session, so no email is sent. If that default changes, the register printout shows it. The
database results show the sale with `customer_id` 2. The receipt has the known "Change Due
-$0.00".

### `CustomerStandingDiscount` — P2

- **When** the cashier selects Carl Carpenter, then sells `1002`.
- **Then** the line gets Carl's 10% discount automatically: 12.50 less 10% = 11.25. The receipt
  shows the line, a percent-discount line under it, Subtotal 12.50, Discount -1.25 and Total 11.25.

### `ChangeCustomerDuringSale` — P3

- **When** the cashier selects Carl Carpenter, removes him, selects Bella Baker, and completes a
  cash sale of `1001`.
- **Then** the receipt names Bella Baker only.

## 4. Discounts and prices (P2)

The register's discount box gives one line a discount at the till: a markdown the cashier gives,
such as on a chipped mug. OSPOS has no discount an administrator sets on one item beforehand; the
discounts set up in advance are a customer's standing discount (`CustomerStandingDiscount`), an
item kit's discount (`SellItemKit`) and a shop-wide Default Sales Discount in Office ›
Configuration, which applies to every line.

html2ascii prints neither the discount box's value nor the "%"/"$" switch's position (every line
prints `[ ]` and `*$**%*`), so the register page shows a discount only through the line total. The
receipt shows it in words, and the database results show each line's `discount` and
`discount_type` (0 for percent, 1 for a fixed amount).

### `PercentDiscountOnOneLine` — P2, automated

- **When** the cashier sells `1001` and `1002`, sets a 10% discount on the Coffee Mug line, and
  pays cash.
- **Then** Coffee Mug costs 11.25 and the total is 19.25; the receipt shows the discount under the
  mug line and the discount summary (Subtotal 20.50, Discount -1.25).

Automated and approved. The receipt shows "10.00 % Discount" and the discounted 11.25 under the
mug line. The cashier pays after setting the discount: changing a line clears payments already
added. The receipt has the known "Change Due -$0.00".

### `FixedAmountDiscountOnOneLine` — P2, automated

- **When** the cashier sells `1001`, switches its line's discount from "%" to "$", enters 1.00,
  and pays 7.00 cash.
- **Then** the line and receipt show 7.00, with "1.00 Disc" under the line.

Automated and approved. The receipt shows "$1.00 Disc", then Subtotal 8.00, Discount -1.00 and
Total 7.00. The switch and the amount are two separate submissions of the line: the switch sends
the new discount type, and the amount is sent without it, so the line keeps the type it has. The
receipt has the known "Change Due -$0.00".

### `DiscountOver100PercentIsRefused` — P2, automated

- **When** the cashier scans `1002` and enters a 150% discount on its line.
- **Then** the register shows "Percentage discount cannot exceed 100%." and the line is unchanged.

Automated and approved. The line total stays 12.50. Nothing is sold, so there are no database
results.

### `FixedDiscountMoreThanLineIsRefused` — P3

- **When** the cashier enters a fixed discount of 10.00 on Coffee Beans (8.00).
- **Then** the register shows "Discount cannot exceed the item total."

Expected to fail, not yet run: `Sales::postEditItem()` checks for this only when the request carries
`discount_type`, and typing an amount doesn't send it (only the "%"/"$" switch does). So a 10.00
discount after switching to "$" will probably be accepted. If so, approve what happens and note it
here as known wrong output, like "Change Due -$0.00".

### `OverridePriceOnTheRegister` — P2, automated

- **When** the cashier changes the Coffee Mug price on its line to 10.00 and pays cash.
- **Then** the receipt shows the mug at 10.00. The item's catalogue price stays 12.50.

Automated and approved. The admin may change prices (the `sales_change_price` permission). The
database results show the sale line at 10.00 and no change to `ospos_items`, which is how the test
checks the catalogue price. The receipt has the known "Change Due -$0.00".

### `SellItemKit` — P2, automated

- **When** the cashier scans the Coffee Gift Set (`3001`) and pays cash.
- **Then** the cart and receipt show Coffee Beans 250g and Coffee Mug with the 10% kit discount
  (7.20 + 11.25 = 18.45, if the kit is priced as the sum of its items), and both items' stock goes
  down by one. The kit's price and print options change what the receipt lists; start with the
  defaults.

Automated and approved. The kit is in the test's own folder (`ospos_item_kits.table`,
`ospos_item_kit_items.table`), with default price and print options and no kit item of its own
(`item_id` 0). The use case scans it by name, `scan_item("Coffee Gift Set")`, like an item: the
kit has its own number, 3001, and the rig puts kits in its name-to-number map. (OSPOS also
accepts `KIT 1`, the kit's ID, but that isn't a name a scenario would use. Scanning the two items
separately doesn't make a kit: OSPOS doesn't recognise a kit from its parts.) Keep kit numbers
numeric: `Item_kit_items::get_info()` takes the scanned code as an `int`. The receipt lists both items, each with "10.00 % Discount", and
Discount -2.05; the kit's name appears nowhere. The receipt has the known "Change Due -$0.00".

## 5. Stock (P2)

### `StockGoesDownAfterSale` — P2

- **When** the cashier sells 2 × `1001` for cash, then opens Items.
- **Then** Coffee Beans 250g shows 18 in stock (checkpoint after the receipt).

### `SellingBelowReorderLevelWarns` — P2

- **When** the cashier scans `1002` twice (stock 3, reorder level 2).
- **Then** the register shows "Warning: Desired Quantity is below Reorder Level for that Item."
  The sale can still be completed.

### `SellingMoreThanInStockWarns` — P2

- **When** the cashier sets the Coffee Mug quantity to 4 (only 3 in stock) and completes the sale.
- **Then** the register shows "Warning: Desired Quantity is insufficient. You can still process the
  sale, but audit your inventory."; the sale completes, and Items shows -1 in stock.

### `ServiceItemHasNoStockWarning` — P3

- **When** the cashier sells 10 × `2001` Gift Wrapping.
- **Then** there is no stock warning and the receipt shows 20.00.

## 6. Pausing and abandoning a sale (P2)

### `SuspendAndResumeSale` — P2

- **When** the cashier selects Bella Baker, scans `1001` and `1003`, and presses *Suspend*. Then the
  cashier serves someone else: sells `1002` for cash. Then opens *Suspended*, unsuspends Bella's
  sale and pays 12.00 cash.
- **Then** after suspending, the register is empty and shows "Sale suspend successful."; the
  suspended list shows Bella's sale (checkpoint); after unsuspending, the cart holds her two items
  again; the receipts are POS 1 (the mug) and POS 2 (Bella's).

### `CancelSale` — P2

- **When** the cashier scans two items, selects a customer, adds a payment, and presses *Cancel*.
- **Then** the register is empty: no items, no customer, no payments, and no sale is recorded.

## 7. Returns (P2)

### `ReturnOneItemForCash` — P2

- **When** the cashier switches the register to *Return*, scans `1002`, and refunds 12.50 cash.
- **Then** the cart shows quantity -1; the receipt shows Total -12.50 and the refund; Coffee Mug
  stock goes from 3 to 4.

### `ReturnWholeSaleByReceiptNumber` — P2

- **History**: POS 1 (Bella Baker, 2 × Coffee Beans 250g, 16.00 cash).
- **When** the cashier switches to *Return*, enters `POS 1` in *Find or Scan Item or Receipt*, and
  refunds cash.
- **Then** the cart fills with the items of POS 1 (Coffee Beans 250g at quantity -2); the return
  receipt shows Total -16.00 and is POS 2. Whether Bella Baker is carried over is one of the things
  the approved printout will settle.

### `ReturnToGiftCard` — P3

- **When** the cashier returns `1003` and gives the refund as credit on gift card `2`.
- **Then** card 2 is worth 4.00 afterwards.

## 8. Quotes, invoices and work orders (P2–P3)

The register's mode menu offers Sales Receipt, Quote, Invoice and Return (and Work Order when
enabled). Quotes, invoices and work orders need a customer.

### `QuoteForCustomer` — P2

- **When** the cashier switches to *Quote*, selects Carl Carpenter, adds `1002` × 2, and presses
  *Quote*.
- **Then** the quote shows Carpenter & Co, the items with Carl's discount, a quote number, and no
  payments. Stock is unchanged, and the quote appears under *Suspended*.

### `InvoiceForCustomer` — P2

- **When** the cashier switches to *Invoice*, selects Bella Baker, sells `1001` and pays cash.
- **Then** the invoice shows Bella's details, Invoice # 1 (the default format `$CO` is a running
  count), the items, totals and payment.

### `InvoiceWithoutCustomerIsBlocked` — P3

- **When** the cashier switches to *Invoice* and adds an item without selecting a customer.
- **Then** the customer box is labelled "(Required)" and the sale can't be invoiced.

### `WorkOrder` — P3

- **Given** work orders enabled in configuration.
- **When** the cashier switches to *Work Order*, selects Bella Baker, adds Gift Wrapping, and
  completes it.
- **Then** the work order document shows a work order number and no prices (unless *price work
  orders* is ticked).

## 9. What the receipt shows: shop settings (P3)

These need settings changed before the sale. They protect the receipt layout a shop has chosen.

### `ReceiptShowsSalesTax` — P3

- **Given** an 8% tax "Sales Tax" on all items, and *Show taxes on receipt* switched on.
- **When** the cashier sells `1001` and pays cash.
- **Then** the receipt shows Subtotal 8.00, "8% Sales Tax 0.64", Total 8.64.

### `TaxIncludedInPrices` — P3

- **Given** 8% tax with *Tax included* switched on.
- **When** the cashier sells `1001`.
- **Then** the total stays 8.00 and the receipt shows the tax inside it.

### `ShortReceiptTemplate` — P3

- **Given** the receipt template set to the short receipt (and, as a separate test, 58 mm).
- **When** the same sale as `CashSaleWithChange`.
- **Then** the printout shows the shorter layout. Comparing it with `CashSaleWithChange` shows what
  each template leaves out.

### `CashRoundingToFiveCents` — P3

- **Given** cash rounding to the nearest 0.05.
- **When** the cashier sells an item priced 8.02 for cash.
- **Then** the register and receipt show a Cash Adjustment and a cash total of 8.00.

### `CompanyDetailsAndReturnPolicyOnReceipt` — P3

- **Given** a company name, address, phone and a two-line return policy set in Office ›
  Configuration.
- **When** the cashier completes `CashSaleWithChange`.
- **Then** the receipt header and footer show the new details, line breaks kept.

### `GermanNumberFormat` — P3

- **Given** the locale set to German (`de_DE`): decimal comma, € after the amount.
- **When** the cashier sells `1002` and tenders "20,00" in cash.
- **Then** prices read 12,50 €, the change is 7,50 €. Decimal-comma locales are a known source of
  bugs in OSPOS (see `AGENTS.md`), so this scenario is good value once the basics pass.

## 10. After the sale (P2–P3)

### `ReprintReceipt` — P2

- **History**: POS 1.
- **When** the manager opens Sales › Daily Sales, chooses POS 1 and opens its receipt.
- **Then** the receipt matches what the customer got: same items, payment and Sale ID.

### `DailySalesAfterTwoSales` — P2

- **When** the cashier completes two sales (`CashSaleWithChange`, then one by credit card) and
  presses *Daily Sales* on the second receipt.
- **Then** the list shows both sales with their totals and payment types, and the day's total
  (checkpoint).

### `EditCompletedSale` — P3

- **History**: POS 1.
- **When** the manager edits POS 1, changes the customer to Carl Carpenter and the payment type to
  Debit Card, and saves.
- **Then** the reprinted receipt shows the new customer and payment.

### `DeleteSaleRestoresStock` — P3

- **History**: POS 1, with Coffee Beans stock at 18.
- **When** the manager deletes POS 1.
- **Then** it disappears from Daily Sales and Coffee Beans stock is back at 20.

## Supporting flow: buying stock in

"Buying items" can also mean the shop buying from a supplier (Receivings). It is not part of
selling, but it feeds the stock the sales tests depend on.

### `ReceiveStockFromSupplier` — P3

- **When** the manager opens Receivings, receives 10 × `1002`, and completes.
- **Then** the receiving receipt shows the items, and Coffee Mug stock goes from 3 to 13.

## Not planned for now

| Area | Why not yet |
|---|---|
| Emailing a receipt or invoice | Needs a mail server; record it with CaptureMock later (texttest-mock-commands / texttest-mock-http) |
| Printing | The browser print dialog is outside the page; the printed content is what the receipt page already shows |
| Restaurant tables, reward points, customer packages | Off by default and specialist; add if a shop that uses them asks |
| Several stock locations | Needs location permissions set up; worth adding after the stock scenarios pass |
| India GST, tax jurisdictions, tax codes | Specialist tax setups; one `ReceiptShowsSalesTax` covers the common case |
| Employees with fewer permissions (no price changes, no deletes) | Valuable, but about permissions rather than selling; a separate group later |
| Keyboard shortcuts on the register | A usability detail; the help dialog could be a cheap smoke test later |

## Notes for automating these

- **Checkpoints.** The rig saves no pages itself. Each use case saves the pages it wants compared,
  named after what they show, with `print_page(<name>)`: the shop tests save `register_page` just
  before completing and `receipt_page` after, and don't save the login page. Further pages, such
  as a list after the receipt, can be saved the same way; `*_page` in `config.ospos` already
  collates any of them.
- **Things that change every run.** The receipt shows the transaction date and time, and quote and
  work order numbers include the year (`Q26000001`). These need `[run_dependent_text]` filters like
  the header clock. Sale IDs (POS 1, POS 2) are stable, because each test has a fresh database.
- **What html2ascii can't show.** It doesn't print typed values or chosen dropdown options, so an
  amount typed into *Amount Tendered* or the mode chosen in the menu won't appear in a printout:
  check them through what they cause (the payment line, the mode's heading). The receipt barcode
  is inline SVG and may print as nothing; the Sale ID under it does print.
- **Test names** are paths in the suite tree: `CashSaleWithChange` is `shop/CashSaleWithChange`.
- **One act per test.** Scenarios marked "History" start from an earlier sale in their data, not by
  making that sale in the same test, so a change to selling can't break the return and reprint
  tests in confusing ways.
- **Suggested order:** `CashSaleWithChange` first (it shakes out loading data, the checkpoint step
  and the date filter), then the rest of P1, then P2 by section.

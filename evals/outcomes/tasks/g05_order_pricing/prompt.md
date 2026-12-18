Checkout ticket: the order-pricing pieces are scattered across five standalone modules and customers have reported wrong totals. Please fix or finish each module according to its docstring (names and signatures stay, constants stay; `test_visible.py` shows the call style):

- `tax.py`: tax and tax-inclusive price splitting are not written yet.
- `allocation.py`: splitting an amount across lines by weight loses or misplaces cents.
- `shipping.py`: the shipping-cost function is not written yet (the rate tables are already in the file).
- `coupons.py`: stacked coupons give the wrong total, can push an order below zero, and the same code can be used twice.
- `invoice_text.py`: the plain-text invoice has a fixed layout and currency; it needs a configurable width and currency symbol, and today's output must not change for existing callers.

Each module is independent. Standard library only.

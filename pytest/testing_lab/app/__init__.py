"""
A tiny online-shop backend — the code under test for the testing lab.

Read it like you'd read a colleague's PR before writing tests for it:
    models.py        → plain dataclasses (Customer, Product, Order, ...)
    errors.py        → domain exceptions
    pricing.py       → pure functions (discounts, VAT, price parsing)
    catalog.py       → CSV import/export (files + logging)
    config.py        → settings from env vars and shop.toml
    promotions.py    → time-dependent logic
    clock.py         → the one place that asks "what time is it?"
    payments.py      → HTTP client for a payment provider (requests)
    notifications.py → e-mail via smtplib
    services.py      → OrderService: business logic wired to collaborators
    reports.py       → daily sales report job (capstone)
"""

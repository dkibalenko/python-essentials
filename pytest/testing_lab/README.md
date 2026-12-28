# pytest testing lab — unit testing

Learn by doing: you write tests for a small but realistic shop backend
(`app/`), and a **mutation checker** tells you whether those tests would
actually catch bugs.

## Setup (once)

```powershell
# from the repo root, with .venv activated
pip install -r requirements.txt      # pytest, pytest-mock, factory_boy
cd pytest/testing_lab                # ALWAYS run from here
```

## The app under test

A tiny online shop backend. A customer places an order for some products.
The shop checks stock, works out the price (discount + VAT), charges the
card through an external payment provider, saves the order and e-mails a
confirmation. Paid orders can be cancelled (refund + restock). A nightly
job e-mails a sales report. There's no web layer or database: just the
business logic and its boundaries, which is where unit tests live.

### The main flow: `OrderService.place_order`

```text
customer + items
   │
   ├─ customer inactive? ───────────────► InactiveCustomerError   (nothing else happens)
   ├─ no items? ────────────────────────► ValueError
   ├─ check stock for EVERY item ───────► OutOfStockError         (nothing reserved yet)
   ├─ build Order(created_at=utcnow())
   ├─ total = calculate_total(order)      subtotal − discount + VAT
   ├─ reserve stock for every item
   ├─ payments.charge(total, key=uuid4())
   │     └─ PaymentError ──► release stock, save order as FAILED, re-raise
   ├─ status = PAID, save order
   └─ e-mail confirmation
         └─ any error ──► log it, order still succeeds
```

### Modules: what they promise, and how you test them

Read the modules in this order. The **kind of dependency** a module has
decides which testing tool fits, and that's how the exercises are ordered.

| Module | Business rules (the spec) | Depends on | Tool | Ex |
| --- | --- | --- | --- | --- |
| `models.py` | `OrderItem.subtotal` = price × quantity · `Order.subtotal` = sum of items · `Order.item_count` = sum of quantities | nothing | plain asserts | 07 |
| `pricing.py` | **Tier discount:** REGULAR 0%, SILVER 5%, GOLD 12% · **Bulk:** +5% when subtotal **≥ 1000.00** · **Cap:** never above 15% · **VAT:** UA 20%, DE 19%, PL 23%, US 0%; country code ignores case/whitespace; unknown → `UnsupportedCountryError` · **Rounding:** to cents, half-up · `parse_price`: strips `$ € ₴ , whitespace` (US format); rejects empty, non-numeric, NaN/Infinity, negative | nothing (pure) | parametrize | 01 |
| `catalog.py` | `load_price_list`: CSV `sku,price`; missing columns → `ValueError`; missing file → `FileNotFoundError`; bad price or empty SKU → row skipped + WARNING `"<file>:<line>: ..."`; duplicate SKU → last wins + WARNING · `export_orders_csv`: creates parent dirs; header + one row per order (`items` = total quantity, `subtotal` 2 dp); returns rows written *excluding* header | file system, logging | `tmp_path`, `caplog`, fixtures | 02 |
| `config.py` | lookup order **env var → `shop.toml` in cwd → default** · `PAYMENT_API_KEY` required (empty counts as missing) · `PAYMENT_TIMEOUT` must be a positive number · `DEBUG` true for `1/true/yes/on`, any case | `os.environ`, cwd | monkeypatch | 03 |
| `promotions.py` | happy hour = Mon–Fri, 17:00 ≤ time < 19:00 UTC | the real clock | monkeypatch | 03 |
| `services.py` | the flow above, plus `cancel_order`: only **PAID** orders; refund the payment, release stock, mark CANCELLED, **persist** via `update()`; unknown id → `OrderNotFoundError`, wrong status → `InvalidOrderStateError` | 4 injected collaborators + `uuid4`/`utcnow` imported directly | mocks (04), patch (05), fakes (06) | 04–07 |
| `payments.py` | `POST /charges` with `Authorization: Bearer <key>`, `Idempotency-Key`, a timeout; amount sent as a string · 402 → `PaymentDeclinedError(reason)` · any other ≥ 400 → `PaymentGatewayError` · timeout/connection error → `PaymentGatewayError` **chained** to the cause · refund → `POST /charges/<id>/refund` | `requests` (network) | patch / mocker | 05 |
| `notifications.py` | open SMTP → `starttls()` → `login()` **only if a username is set** → `send_message()` with correct To/Subject/body | `smtplib` (network) | patch a context manager | 05 |
| `reports.py` | PAID orders from the last 24 h (by the *injected* clock) → `sales-YYYY-MM-DD.csv` + summary e-mail; still writes the file and sends the e-mail when there are zero sales | repo, notifier, file system, clock | your choice | 08 |

### How to find edge cases

For each rule in the table, go through this checklist **before** writing
any test code. Write down the cases as a comment, then turn them into tests.

| Ask yourself | Example question in this app | Mostly in |
| --- | --- | --- |
| **Classes:** what groups of input behave the same? One case per group | each tier; each country; valid vs invalid price strings | 01 |
| **Boundaries:** below, *exactly at*, above every threshold | subtotal 999.99 / 1000.00; 16:59 / 17:00 / 18:59 / 19:00 | 01, 03 |
| **Interacting rules:** what happens when two rules combine? | tier + bulk → does the cap kick in? | 01, 07 |
| **Inputs that tell the modes apart:** would a *wrong* implementation give a different answer for this input? | which amount rounds differently under half-up, truncation and banker's rounding? | 01 |
| **Messy input:** what does real data look like? | lowercase country codes, `"$1,234.5"`, CRLF line endings, a header-only file | 01, 02 |
| **Error paths:** which exception, with what message or attributes? | `OutOfStockError.sku/requested/available`; `exc.__cause__` | all |
| **Nothing happened:** on failure, what must *not* have happened? | inactive customer → no stock check, no charge | 04, 06 |
| **Order of side effects:** does A happen before B? | stock checked for *all* items before *any* is reserved; starttls before login | 04, 05 |
| **Cleanup on failure:** is earlier work undone? | declined payment → stock released, order saved as FAILED | 04, 06 |
| **Failures that must not spread:** what is allowed to fail? | a mail outage must not fail a paid order | 04, 06 |
| **Persistence:** is the change actually saved, or only changed in memory? | `cancel_order` must call `update()` | 06 |
| **Hidden inputs:** environment, cwd, clock, random | env var vs `shop.toml`; `uuid4`; `utcnow` | 03, 05, 08 |
| **The exact data sent across a boundary:** what crosses the wire? | URL, headers, timeout, JSON payload, e-mail recipient | 05 |
| **Empty and zero:** empty list, empty file, zero sales | `place_order(c, [])`; report with no paid orders | 02, 04, 08 |

Two habits make the difference:

1. **Work out expected values by hand** and write the arithmetic in a comment
   (`# 1200 → 15% cap → 1020 → +20% VAT = 1224.00`). An expected value
   computed by the same formula as the code proves nothing.
2. **Before each test, name the bug it would catch.** If you can't, the test
   is probably redundant. `check.py` then tells you which bugs you missed.

## The loop for every exercise

```powershell
pytest exercises/test_01_parametrize.py -v     # 1. make your tests pass
python check.py 01                             # 2. are they any good?
pytest solutions/test_01_parametrize.py -v     # 3. only then: compare
```

`check.py` injects one planted bug at a time ("mutants", 50+ of them) into
the app and re-runs your tests:

```
[KILLED]   pricing.bulk_boundary           ← a test failed: you caught the bug
[SURVIVED] pricing.bankers_rounding        ← everything stayed green: a gap
           hint: Rounding must be HALF-UP (0.125 → 0.13). ...
```

Coverage tells you which lines *ran*. Mutation checking tells you whether
your *asserts would notice* if those lines were wrong. Aim for every mutant
killed. `mutants.py` lists them all, so it's a spoiler: open it only when a
hint isn't enough.

## Path

| #   | File                              | Code under test                    | You practise                                                         |
|-----|-----------------------------------|------------------------------------|----------------------------------------------------------------------|
| 01  | `test_01_parametrize.py`          | `pricing.py`                       | parametrize, `pytest.param` ids, stacked params, `raises`, xfail     |
| 02  | `test_02_fixtures.py`             | `catalog.py`                       | `tmp_path`, `caplog`, factory fixtures, yield teardown, scopes, params, conftest |
| 03  | `test_03_monkeypatch.py`          | `config.py`, `promotions.py`       | `setenv`/`delenv`/`chdir`/`setattr`/`setitem`, autouse, freezing time |
| 04  | `test_04_mocks.py`                | `services.py` (place_order)        | Mock/MagicMock, `return_value`, `side_effect`, `call_args`, autospec  |
| 05  | `test_05_patching.py`             | `payments.py`, `notifications.py`  | `patch`, where to patch, `patch.object`/`dict`, `mocker`, spy, context managers |
| 05b | `test_05b_fix_broken_tests.py`    | —                                  | debug 8 broken tests written by a "colleague"                         |
| 06  | `test_06_fakes.py` + `fakes.py`   | `services.py` (place + cancel)     | hand-written fakes, state vs interaction testing                     |
| 07  | `test_07_factory_boy.py` + `factories.py` | models, pricing, services  | Sequence, LazyAttribute, SubFactory, Trait, `__` overrides, batches  |
| 08  | `test_08_capstone.py`             | `reports.py`                       | blank page: choose the right tool per collaborator                   |

Each exercise file opens with a short WHY / TOOLKIT / GOTCHAS note,
then numbered tasks. Replace each `pytest.fail("TODO")` with a real test;
change signatures and add decorators/fixtures freely.

## Layout

```
testing_lab/
├── app/            code under test — read it, don't change it
├── exercises/      YOUR work (conftest.py, fakes.py, factories.py, test_*.py)
├── solutions/      reference answers (all mutants killed)
├── mutants.py      the planted bugs (spoilers)
├── check.py        mutation checker
├── conftest.py     adds --mutant; nothing to edit
└── pytest.ini      pythonpath, importlib mode, strict markers
```

## Useful flags

```powershell
pytest exercises/test_02_fixtures.py -k duplicate   # run tests whose name matches
pytest ... -x                                       # stop at first failure
pytest ... --lf                                     # re-run last failures only
pytest ... --setup-show                             # watch fixtures set up / tear down
pytest ... -l                                       # show locals in tracebacks
pytest ... --fixtures                               # list available fixtures
pytest ... --mutant pricing.no_cap                  # run with one bug injected yourself
python check.py all                                 # check every exercise
```

## Next: integration testing (part 2)

Unit tests replace collaborators; integration tests use real ones. Planned
follow-up: SQLAlchemy repository on a real database (transaction-per-test
fixtures), FastAPI `TestClient` with `dependency_overrides`, Django test DB
with `pytest-django`, HTTP at the transport level with `responses`/`respx`,
and contract tests that run the same suite against a fake and a real repository.

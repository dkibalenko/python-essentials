"""
Planted bugs ("mutants") for mutation-checking your tests.

    SPOILER WARNING: reading this file tells you exactly which bugs your
    tests must catch. Write your tests first, run `python check.py NN`,
    and only peek here if a mutant survives and the hint isn't enough.

How it works: each mutant swaps the *code object* of one real function
for a buggy copy. Swapping `__code__` (instead of rebinding a name)
mutates the function object itself, so every reference to it sees the
bug — including names already imported with `from app.x import f`.
The buggy copy's global names resolve in the ORIGINAL module.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Mutant:
    name:      str
    exercises: tuple[str, ...]
    hint:      str
    apply:     Callable[[], None]


MUTANTS: dict[str, Mutant] = {}


def mutant(name: str, *, exercises: tuple[str, ...], hint: str) -> Callable[[Callable[[], None]], Callable[[], None]]:
    def register(apply: Callable[[], None]) -> Callable[[], None]:
        MUTANTS[name] = Mutant(name=name, exercises=exercises, hint=hint, apply=apply)
        return apply
    return register


def _swap(target: Any, replacement: Any) -> None:
    target.__code__ = replacement.__code__


# ═══════════════════════════════════════════════════════════════
# 01 — pricing
# ═══════════════════════════════════════════════════════════════

@mutant("pricing.bulk_boundary", exercises=("01",),
        hint="The bulk bonus applies at subtotal >= 1000.00. Do you test EXACTLY 1000.00?")
def _() -> None:
    import app.pricing as module

    def discount_rate(tier, subtotal):
        rate = TIER_DISCOUNTS[tier]
        if subtotal > BULK_THRESHOLD:
            rate += BULK_BONUS
        return min(rate, MAX_DISCOUNT)
    _swap(module.discount_rate, discount_rate)


@mutant("pricing.no_cap", exercises=("01", "07"),
        hint="GOLD (12%) + bulk (5%) = 17%, but the discount is capped at 15%. Is the cap tested?")
def _() -> None:
    import app.pricing as module

    def discount_rate(tier, subtotal):
        rate = TIER_DISCOUNTS[tier]
        if subtotal >= BULK_THRESHOLD:
            rate += BULK_BONUS
        return rate
    _swap(module.discount_rate, discount_rate)


@mutant("pricing.country_case", exercises=("01",),
        hint="apply_vat must accept 'de', ' DE ' — any case, surrounding whitespace.")
def _() -> None:
    import app.pricing as module

    def apply_vat(amount, country):
        try:
            rate = VAT_RATES[country]
        except KeyError:
            raise UnsupportedCountryError(f"No VAT rate for country {country!r}") from None
        return (amount * (1 + rate)).quantize(CENT, rounding=ROUND_HALF_UP)
    _swap(module.apply_vat, apply_vat)


@mutant("pricing.bankers_rounding", exercises=("01",),
        hint="Rounding must be HALF-UP (0.125 → 0.13). Banker's rounding gives 0.12. "
             "Pick an amount where the two rounding modes disagree.")
def _() -> None:
    import app.pricing as module

    def apply_vat(amount, country):
        try:
            rate = VAT_RATES[country.strip().upper()]
        except KeyError:
            raise UnsupportedCountryError(f"No VAT rate for country {country!r}") from None
        return (amount * (1 + rate)).quantize(CENT)  # default context = ROUND_HALF_EVEN
    _swap(module.apply_vat, apply_vat)


@mutant("pricing.round_down", exercises=("01",),
        hint="apply_vat truncates instead of rounding. Try an amount whose VAT result has a 3rd decimal >= 5.")
def _() -> None:
    import decimal

    import app.pricing as module

    # The buggy copy resolves globals in app.pricing, so the name must exist there.
    # (Importing ROUND_DOWN as a local here would turn it into a closure variable
    #  and make the __code__ swap fail.)
    module.ROUND_DOWN = decimal.ROUND_DOWN  # type: ignore[attr-defined]

    def apply_vat(amount, country):
        try:
            rate = VAT_RATES[country.strip().upper()]
        except KeyError:
            raise UnsupportedCountryError(f"No VAT rate for country {country!r}") from None
        return (amount * (1 + rate)).quantize(CENT, rounding=ROUND_DOWN)
    _swap(module.apply_vat, apply_vat)


@mutant("pricing.negative_price", exercises=("01",),
        hint="parse_price must reject negative prices like '-5'.")
def _() -> None:
    import app.pricing as module

    def parse_price(raw):
        cleaned = _PRICE_NOISE.sub("", raw)
        if not cleaned:
            raise InvalidPriceError(f"Empty price: {raw!r}")
        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            raise InvalidPriceError(f"Not a number: {raw!r}") from None
        if not value.is_finite():
            raise InvalidPriceError(f"Price must be a non-negative number: {raw!r}")
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    _swap(module.parse_price, parse_price)


@mutant("pricing.thousands_separator", exercises=("01",),
        hint="parse_price must handle thousands separators: '$1,234.56'.")
def _() -> None:
    import re

    import app.pricing as module

    module._PRICE_NOISE_MUTANT = re.compile(r"[\s$€₴]")  # type: ignore[attr-defined]

    def parse_price(raw):
        cleaned = _PRICE_NOISE_MUTANT.sub("", raw)
        if not cleaned:
            raise InvalidPriceError(f"Empty price: {raw!r}")
        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            raise InvalidPriceError(f"Not a number: {raw!r}") from None
        if not value.is_finite() or value < 0:
            raise InvalidPriceError(f"Price must be a non-negative number: {raw!r}")
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    _swap(module.parse_price, parse_price)


@mutant("pricing.ignores_tier", exercises=("01", "07"),
        hint="calculate_total must use the CUSTOMER's tier. Test it with a non-REGULAR customer.")
def _() -> None:
    import app.pricing as module

    def calculate_total(order, country):
        subtotal = order.subtotal
        rate = discount_rate(CustomerTier.REGULAR, subtotal)
        discounted = subtotal * (1 - rate)
        return apply_vat(discounted, country)
    _swap(module.calculate_total, calculate_total)


# ═══════════════════════════════════════════════════════════════
# 02 — catalog (files + logging)
# ═══════════════════════════════════════════════════════════════

@mutant("catalog.silent_skip", exercises=("02",),
        hint="A row with a bad price is skipped — but it must also log a WARNING naming file and line. "
             "Assert on caplog.")
def _() -> None:
    import app.catalog as module

    def load_price_list(path):
        prices = {}
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or ())
            if not set(PRICE_LIST_COLUMNS) <= columns:
                raise ValueError(f"{path.name}: expected columns {PRICE_LIST_COLUMNS}, got {reader.fieldnames}")
            for line_no, row in enumerate(reader, start=2):
                sku = (row["sku"] or "").strip()
                if not sku:
                    logger.warning("%s:%d: empty SKU, row skipped", path.name, line_no)
                    continue
                try:
                    price = parse_price(row["price"] or "")
                except InvalidPriceError:
                    continue
                if sku in prices:
                    logger.warning("%s:%d: duplicate SKU %s, overriding", path.name, line_no, sku)
                prices[sku] = price
        return prices
    _swap(module.load_price_list, load_price_list)


@mutant("catalog.bad_row_crashes", exercises=("02",),
        hint="One bad price must NOT abort the whole import.")
def _() -> None:
    import app.catalog as module

    def load_price_list(path):
        prices = {}
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or ())
            if not set(PRICE_LIST_COLUMNS) <= columns:
                raise ValueError(f"{path.name}: expected columns {PRICE_LIST_COLUMNS}, got {reader.fieldnames}")
            for line_no, row in enumerate(reader, start=2):
                sku = (row["sku"] or "").strip()
                if not sku:
                    logger.warning("%s:%d: empty SKU, row skipped", path.name, line_no)
                    continue
                prices[sku] = parse_price(row["price"] or "")
        return prices
    _swap(module.load_price_list, load_price_list)


@mutant("catalog.empty_sku_kept", exercises=("02",),
        hint="A row with an empty SKU must be skipped (with a warning), not stored under ''.")
def _() -> None:
    import app.catalog as module

    def load_price_list(path):
        prices = {}
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or ())
            if not set(PRICE_LIST_COLUMNS) <= columns:
                raise ValueError(f"{path.name}: expected columns {PRICE_LIST_COLUMNS}, got {reader.fieldnames}")
            for line_no, row in enumerate(reader, start=2):
                sku = (row["sku"] or "").strip()
                try:
                    price = parse_price(row["price"] or "")
                except InvalidPriceError as exc:
                    logger.warning("%s:%d: %s, row skipped", path.name, line_no, exc)
                    continue
                prices[sku] = price
        return prices
    _swap(module.load_price_list, load_price_list)


@mutant("catalog.first_wins", exercises=("02",),
        hint="With a duplicate SKU the LAST row wins. Test duplicates with different prices.")
def _() -> None:
    import app.catalog as module

    def load_price_list(path):
        prices = {}
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or ())
            if not set(PRICE_LIST_COLUMNS) <= columns:
                raise ValueError(f"{path.name}: expected columns {PRICE_LIST_COLUMNS}, got {reader.fieldnames}")
            for line_no, row in enumerate(reader, start=2):
                sku = (row["sku"] or "").strip()
                if not sku:
                    logger.warning("%s:%d: empty SKU, row skipped", path.name, line_no)
                    continue
                try:
                    price = parse_price(row["price"] or "")
                except InvalidPriceError as exc:
                    logger.warning("%s:%d: %s, row skipped", path.name, line_no, exc)
                    continue
                if sku in prices:
                    logger.warning("%s:%d: duplicate SKU %s, overriding", path.name, line_no, sku)
                    continue
                prices[sku] = price
        return prices
    _swap(module.load_price_list, load_price_list)


@mutant("catalog.no_header_check", exercises=("02",),
        hint="A CSV without the sku/price columns must raise ValueError, not fail in some random way.")
def _() -> None:
    import app.catalog as module

    def load_price_list(path):
        prices = {}
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for line_no, row in enumerate(reader, start=2):
                sku = (row.get("sku") or "").strip()
                if not sku:
                    logger.warning("%s:%d: empty SKU, row skipped", path.name, line_no)
                    continue
                try:
                    price = parse_price(row.get("price") or "")
                except InvalidPriceError as exc:
                    logger.warning("%s:%d: %s, row skipped", path.name, line_no, exc)
                    continue
                prices[sku] = price
        return prices
    _swap(module.load_price_list, load_price_list)


@mutant("catalog.no_mkdir", exercises=("02", "08"),
        hint="export_orders_csv must create missing parent directories.")
def _() -> None:
    import app.catalog as module

    def export_orders_csv(orders, path):
        rows_written = 0
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(ORDER_EXPORT_HEADER)
            for order in orders:
                writer.writerow([order.id, order.customer.email, order.status.value,
                                 order.item_count, f"{order.subtotal:.2f}"])
                rows_written += 1
        return rows_written
    _swap(module.export_orders_csv, export_orders_csv)


@mutant("catalog.count_includes_header", exercises=("02",),
        hint="export_orders_csv returns the number of ORDER rows, not counting the header.")
def _() -> None:
    import app.catalog as module

    def export_orders_csv(orders, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        rows_written = 0
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(ORDER_EXPORT_HEADER)
            rows_written += 1
            for order in orders:
                writer.writerow([order.id, order.customer.email, order.status.value,
                                 order.item_count, f"{order.subtotal:.2f}"])
                rows_written += 1
        return rows_written
    _swap(module.export_orders_csv, export_orders_csv)


@mutant("catalog.items_not_quantity", exercises=("02",),
        hint="The 'items' column is the total QUANTITY (item_count), not the number of order lines. "
             "Read the file back and check the row contents.")
def _() -> None:
    import app.catalog as module

    def export_orders_csv(orders, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        rows_written = 0
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(ORDER_EXPORT_HEADER)
            for order in orders:
                writer.writerow([order.id, order.customer.email, order.status.value,
                                 len(order.items), f"{order.subtotal:.2f}"])
                rows_written += 1
        return rows_written
    _swap(module.export_orders_csv, export_orders_csv)


# ═══════════════════════════════════════════════════════════════
# 03 — config & promotions (global state)
# ═══════════════════════════════════════════════════════════════

def _config_variant(*, file_wins: bool = False, key_optional: bool = False,
                    strict_debug: bool = False, timeout_leaks: bool = False,
                    zero_timeout_ok: bool = False) -> Callable[..., Any]:
    """Build a buggy load_settings. Flags are baked in as constants via closure-free code."""
    source = '''
def load_settings():
    file_values = _read_config_file(Path.cwd() / CONFIG_FILENAME)

    def lookup(key, default=None):
        if FILE_WINS and key in file_values:
            return str(file_values[key])
        if key in os.environ:
            return os.environ[key]
        if key in file_values:
            return str(file_values[key])
        return default

    api_key = lookup("PAYMENT_API_KEY")
    if not api_key and not KEY_OPTIONAL:
        raise ConfigError("PAYMENT_API_KEY is required")

    raw_timeout = lookup("PAYMENT_TIMEOUT", str(DEFAULT_TIMEOUT))
    if TIMEOUT_LEAKS:
        timeout = float(raw_timeout)
    else:
        try:
            timeout = float(raw_timeout)
        except ValueError:
            raise ConfigError(f"PAYMENT_TIMEOUT must be a number, got {raw_timeout!r}") from None
    if timeout <= 0 and not ZERO_TIMEOUT_OK:
        raise ConfigError(f"PAYMENT_TIMEOUT must be positive, got {timeout}")

    raw_debug = (lookup("DEBUG", "false") or "").strip().lower()
    debug = raw_debug == "true" if STRICT_DEBUG else raw_debug in TRUTHY
    return Settings(
        payment_api_url=lookup("PAYMENT_API_URL", DEFAULT_API_URL),
        payment_api_key=api_key or "",
        timeout_seconds=timeout,
        debug=debug,
    )
'''
    for flag, value in {
        "FILE_WINS": file_wins, "KEY_OPTIONAL": key_optional, "STRICT_DEBUG": strict_debug,
        "TIMEOUT_LEAKS": timeout_leaks, "ZERO_TIMEOUT_OK": zero_timeout_ok,
    }.items():
        source = source.replace(flag, str(value))
    namespace: dict[str, Any] = {}
    exec(source, namespace)  # noqa: S102 — trusted, local source
    return namespace["load_settings"]


def _config_mutant(**flags: bool) -> Callable[[], None]:
    def apply() -> None:
        import app.config as module
        _swap(module.load_settings, _config_variant(**flags))
    return apply


mutant("config.file_wins", exercises=("03",),
       hint="An env var must override the same key in shop.toml.")(_config_mutant(file_wins=True))
mutant("config.key_optional", exercises=("03",),
       hint="A missing (or empty) PAYMENT_API_KEY must raise ConfigError. "
            "Make sure your machine's real env vars can't leak into the test.")(_config_mutant(key_optional=True))
mutant("config.strict_debug", exercises=("03",),
       hint="DEBUG accepts 1/true/yes/on in any case. Parametrize over truthy AND falsy values.")(
    _config_mutant(strict_debug=True))
mutant("config.timeout_leaks", exercises=("03",),
       hint="PAYMENT_TIMEOUT=abc must raise ConfigError, not a raw ValueError.")(_config_mutant(timeout_leaks=True))
mutant("config.zero_timeout_ok", exercises=("03",),
       hint="PAYMENT_TIMEOUT must be positive — 0 and negatives are ConfigError.")(
    _config_mutant(zero_timeout_ok=True))


@mutant("promotions.end_inclusive", exercises=("03",),
        hint="Happy hour ends BEFORE 19:00. Test 18:59 and 19:00.")
def _() -> None:
    import app.promotions as module

    def is_happy_hour():
        now = datetime.now(UTC)
        return now.weekday() < SATURDAY and HAPPY_HOUR_START <= now.hour <= HAPPY_HOUR_END
    _swap(module.is_happy_hour, is_happy_hour)


@mutant("promotions.weekends", exercises=("03",),
        hint="No happy hour on Saturday/Sunday.")
def _() -> None:
    import app.promotions as module

    def is_happy_hour():
        now = datetime.now(UTC)
        return HAPPY_HOUR_START <= now.hour < HAPPY_HOUR_END
    _swap(module.is_happy_hour, is_happy_hour)


# ═══════════════════════════════════════════════════════════════
# 04 / 05 / 06 / 07 — OrderService
# ═══════════════════════════════════════════════════════════════

_PLACE_ORDER_SOURCE = '''
def place_order(self, customer, items):
    if not customer.is_active and not INACTIVE_ALLOWED:
        raise InactiveCustomerError(f"Customer {customer.id} is inactive")
    if not items:
        raise ValueError("Order must contain at least one item")

    for item in items:
        available = self._inventory.get_stock(item.product.sku)
        if available < item.quantity:
            raise OutOfStockError(item.product.sku, item.quantity, available)
        if RESERVE_WHILE_CHECKING:
            self._inventory.reserve(item.product.sku, item.quantity)

    order = Order(id=None, customer=customer, items=items,
                  created_at=(datetime.now() if NAIVE_CREATED_AT else utcnow()))
    total = order.subtotal if CHARGES_SUBTOTAL else calculate_total(order, self._country)

    if not RESERVE_WHILE_CHECKING:
        for item in items:
            self._inventory.reserve(item.product.sku, item.quantity)

    try:
        charge_id = self._payments.charge(
            amount=total,
            currency=CURRENCY,
            customer_email=customer.email,
            idempotency_key=("order" if STATIC_KEY else str(uuid4())),
        )
    except PaymentError:
        if not NO_RELEASE:
            for item in items:
                self._inventory.release(item.product.sku, item.quantity)
        order.status = OrderStatus.FAILED
        if not FAILED_NOT_SAVED:
            self._orders.add(order)
        logger.warning("Payment failed for customer %s", customer.id)
        raise

    order.status = OrderStatus.PAID
    order.payment_id = charge_id
    saved = self._orders.add(order)

    if NOTIFY_PROPAGATES:
        self._notifier.send(to=customer.email, subject=f"Order #{saved.id} confirmed",
                            body=f"Thank you! Total charged: {total} {CURRENCY}")
    else:
        try:
            self._notifier.send(to=customer.email, subject=f"Order #{saved.id} confirmed",
                                body=f"Thank you! Total charged: {total} {CURRENCY}")
        except Exception:
            logger.exception("Could not send confirmation for order %s", saved.id)
    return saved
'''

_PLACE_ORDER_FLAGS = ("INACTIVE_ALLOWED", "RESERVE_WHILE_CHECKING", "NAIVE_CREATED_AT",
                      "CHARGES_SUBTOTAL", "STATIC_KEY", "NO_RELEASE", "FAILED_NOT_SAVED",
                      "NOTIFY_PROPAGATES")


def _place_order_mutant(flag: str) -> Callable[[], None]:
    def apply() -> None:
        import app.services as module
        source = _PLACE_ORDER_SOURCE
        for name in _PLACE_ORDER_FLAGS:
            source = source.replace(name, str(name == flag))
        if flag == "NAIVE_CREATED_AT":
            from datetime import datetime
            module.datetime = datetime  # type: ignore[attr-defined]  # services only imports it for typing
        namespace: dict[str, Any] = {}
        exec(source, namespace)  # noqa: S102
        _swap(module.OrderService.place_order, namespace["place_order"])
    return apply


for _name, _flag, _exercises, _hint in [
    ("services.inactive_allowed", "INACTIVE_ALLOWED", ("04",),
     "An inactive customer must get InactiveCustomerError — and NOTHING else may happen "
     "(no stock check, no charge)."),
    ("services.reserve_while_checking", "RESERVE_WHILE_CHECKING", ("04", "06"),
     "Stock must be checked for ALL items before ANY is reserved. Out of stock on the 2nd item "
     "→ the 1st must not have been reserved."),
    ("services.charges_subtotal", "CHARGES_SUBTOTAL", ("04", "07"),
     "The customer must be charged the TOTAL (discount + VAT), not the raw subtotal. "
     "Check the exact `amount` passed to charge()."),
    ("services.no_release_on_decline", "NO_RELEASE", ("04", "06"),
     "When the payment is declined, reserved stock must be released again."),
    ("services.failed_order_not_saved", "FAILED_NOT_SAVED", ("04", "06"),
     "A declined order must still be saved — with status FAILED."),
    ("services.notify_failure_propagates", "NOTIFY_PROPAGATES", ("04", "06"),
     "If sending the confirmation e-mail raises, the order must still succeed (and the error be logged)."),
    ("services.static_idempotency_key", "STATIC_KEY", ("05", "05b"),
     "Each charge must get a fresh idempotency key = str(uuid4()). Patch uuid4 where services LOOKS IT UP."),
    ("services.naive_created_at", "NAIVE_CREATED_AT", ("05", "05b"),
     "created_at must come from app.clock.utcnow (timezone-aware). Patch utcnow where services looks it up "
     "and assert the exact value."),
]:
    mutant(_name, exercises=_exercises, hint=_hint)(_place_order_mutant(_flag))


@mutant("services.cancel_without_refund", exercises=("06",),
        hint="Cancelling a PAID order must refund its payment_id.")
def _() -> None:
    import app.services as module

    def cancel_order(self, order_id):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")
        if order.status != OrderStatus.PAID:
            raise InvalidOrderStateError(f"Cannot cancel order in status {order.status}")
        for item in order.items:
            self._inventory.release(item.product.sku, item.quantity)
        order.status = OrderStatus.CANCELLED
        self._orders.update(order)
        return order
    _swap(module.OrderService.cancel_order, cancel_order)


@mutant("services.cancel_any_status", exercises=("06",),
        hint="Only PAID orders can be cancelled. FAILED/CANCELLED → InvalidOrderStateError.")
def _() -> None:
    import app.services as module

    def cancel_order(self, order_id):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")
        self._payments.refund(order.payment_id)
        for item in order.items:
            self._inventory.release(item.product.sku, item.quantity)
        order.status = OrderStatus.CANCELLED
        self._orders.update(order)
        return order
    _swap(module.OrderService.cancel_order, cancel_order)


@mutant("services.cancel_not_persisted", exercises=("06",),
        hint="cancel_order never calls orders.update(). A real DB would never see the CANCELLED status — "
             "but an in-memory fake that stores REFERENCES hides this. Make your fake store copies.")
def _() -> None:
    import app.services as module

    def cancel_order(self, order_id):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")
        if order.status != OrderStatus.PAID:
            raise InvalidOrderStateError(f"Cannot cancel order in status {order.status}")
        self._payments.refund(order.payment_id)
        for item in order.items:
            self._inventory.release(item.product.sku, item.quantity)
        order.status = OrderStatus.CANCELLED
        return order
    _swap(module.OrderService.cancel_order, cancel_order)


@mutant("services.cancel_no_release", exercises=("06",),
        hint="Cancelling must put the order's stock back.")
def _() -> None:
    import app.services as module

    def cancel_order(self, order_id):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")
        if order.status != OrderStatus.PAID:
            raise InvalidOrderStateError(f"Cannot cancel order in status {order.status}")
        self._payments.refund(order.payment_id)
        order.status = OrderStatus.CANCELLED
        self._orders.update(order)
        return order
    _swap(module.OrderService.cancel_order, cancel_order)


@mutant("models.subtotal_ignores_quantity", exercises=("07",),
        hint="OrderItem.subtotal must multiply by quantity. Use quantities > 1 in your factories/tests.")
def _() -> None:
    import app.models as module

    def subtotal(self):
        return self.product.price
    _swap(module.OrderItem.subtotal.fget, subtotal)


# ═══════════════════════════════════════════════════════════════
# 05 — payments & notifications (patching)
# ═══════════════════════════════════════════════════════════════

_POST_SOURCE = '''
def _post(self, path, payload, *, idempotency_key):
    url = f"{self._settings.payment_api_url.rstrip('/')}{path}"
    headers = {"Authorization": (self._settings.payment_api_key if RAW_AUTH
                                 else f"Bearer {self._settings.payment_api_key}")}
    if not NO_IDEMPOTENCY:
        headers["Idempotency-Key"] = idempotency_key
    kwargs = {} if NO_TIMEOUT else {"timeout": self._settings.timeout_seconds}
    if TIMEOUT_LEAKS:
        response = requests.post(url, json=payload, headers=headers, **kwargs)
    else:
        try:
            response = requests.post(url, json=payload, headers=headers, **kwargs)
        except (requests.Timeout, requests.ConnectionError) as exc:
            if NOT_CHAINED:
                raise PaymentGatewayError(f"Payment provider unreachable: {exc}") from None
            raise PaymentGatewayError(f"Payment provider unreachable: {exc}") from exc

    if response.status_code == 402 and not DECLINE_AS_GATEWAY:
        raise PaymentDeclinedError(response.json().get("reason", "unknown"))
    if response.status_code >= 400:
        logger.error("Payment provider returned %d for %s", response.status_code, path)
        raise PaymentGatewayError(f"Payment provider error: HTTP {response.status_code}")
    return response.json()
'''
_POST_FLAGS = ("RAW_AUTH", "NO_IDEMPOTENCY", "NO_TIMEOUT", "TIMEOUT_LEAKS", "NOT_CHAINED",
               "DECLINE_AS_GATEWAY")


def _post_mutant(flag: str) -> Callable[[], None]:
    def apply() -> None:
        import app.payments as module
        source = _POST_SOURCE
        for name in _POST_FLAGS:
            source = source.replace(name, str(name == flag))
        namespace: dict[str, Any] = {}
        exec(source, namespace)  # noqa: S102
        _swap(module.PaymentClient._post, namespace["_post"])
    return apply


for _name, _flag, _hint in [
    ("payments.raw_auth_header", "RAW_AUTH", "The Authorization header is 'Bearer <key>'. Assert the exact headers."),
    ("payments.no_idempotency_header", "NO_IDEMPOTENCY", "Every request must send the Idempotency-Key header."),
    ("payments.no_timeout", "NO_TIMEOUT", "requests.post must get timeout=settings.timeout_seconds. "
                                          "Assert the kwargs of the mocked call."),
    ("payments.timeout_leaks", "TIMEOUT_LEAKS", "A requests.Timeout must become PaymentGatewayError. "
                                                "Use side_effect to make the mock raise."),
    ("payments.not_chained", "NOT_CHAINED", "The PaymentGatewayError must chain the original exception "
                                            "(`raise ... from exc`). Check exc_info.value.__cause__."),
    ("payments.decline_as_gateway", "DECLINE_AS_GATEWAY", "HTTP 402 → PaymentDeclinedError carrying the reason."),
]:
    exercises = ("05", "05b") if _flag in ("NO_TIMEOUT", "TIMEOUT_LEAKS") else ("05",)
    mutant(_name, exercises=exercises, hint=_hint)(_post_mutant(_flag))


@mutant("payments.refund_wrong_url", exercises=("05", "05b"),
        hint="refund() posts to {base}/charges/{charge_id}/refund.")
def _() -> None:
    import app.payments as module

    def refund(self, charge_id):
        self._post(f"/refunds/{charge_id}", {}, idempotency_key=f"refund-{charge_id}")
    _swap(module.PaymentClient.refund, refund)


@mutant("notifications.always_login", exercises=("05",),
        hint="Without a username, SmtpEmailSender must NOT call login().")
def _() -> None:
    import app.notifications as module

    def send(self, to, subject, body):
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
            smtp.starttls()
            smtp.login(self._username, self._password or "")
            smtp.send_message(message)
    _swap(module.SmtpEmailSender.send, send)


@mutant("notifications.no_starttls", exercises=("05", "05b"),
        hint="starttls() must be called before login/send. Remember: the object you need is "
             "SMTP.return_value.__enter__.return_value.")
def _() -> None:
    import app.notifications as module

    def send(self, to, subject, body):
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
            if self._username:
                smtp.login(self._username, self._password or "")
            smtp.send_message(message)
    _swap(module.SmtpEmailSender.send, send)


@mutant("notifications.never_login", exercises=("05", "05b"),
        hint="With username/password configured, send() must call login(username, password). "
             "If your test replaces send() itself, it can't notice anything inside send().")
def _() -> None:
    import app.notifications as module

    def send(self, to, subject, body):
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
            smtp.starttls()
            smtp.send_message(message)
    _swap(module.SmtpEmailSender.send, send)


@mutant("notifications.wrong_recipient", exercises=("05",),
        hint="Inspect the EmailMessage passed to send_message: To, Subject, body.")
def _() -> None:
    import app.notifications as module

    def send(self, to, subject, body):
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = self._sender
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
            smtp.starttls()
            if self._username:
                smtp.login(self._username, self._password or "")
            smtp.send_message(message)
    _swap(module.SmtpEmailSender.send, send)


# ═══════════════════════════════════════════════════════════════
# 08 — capstone: DailySalesReport
# ═══════════════════════════════════════════════════════════════

_REPORT_SOURCE = '''
def run(self):
    now = utcnow() if IGNORES_CLOCK else self._clock()
    window = timedelta(days=7) if WRONG_WINDOW else REPORT_WINDOW
    recent = self._orders.list_created_since(now - window)
    paid = recent if INCLUDES_UNPAID else [o for o in recent if o.status == OrderStatus.PAID]
    revenue_source = recent if REVENUE_UNPAID else paid
    revenue = sum((o.subtotal for o in revenue_source), start=Decimal("0"))
    report_day = f"{now:%Y%m%d}" if BAD_DATE_FORMAT else f"{now:%Y-%m-%d}"
    path = self._output_dir / f"sales-{report_day}.csv"
    export_orders_csv(paid, path)
    if paid or not SKIP_EMPTY_MAIL:
        self._notifier.send(
            to=self._recipient,
            subject=f"Daily sales {report_day}: {len(paid)} orders",
            body=f"Revenue (before discounts and VAT): {revenue:.2f} EUR",
        )
    return path
'''
_REPORT_FLAGS = ("IGNORES_CLOCK", "WRONG_WINDOW", "INCLUDES_UNPAID", "REVENUE_UNPAID",
                 "BAD_DATE_FORMAT", "SKIP_EMPTY_MAIL")


def _report_mutant(flag: str) -> Callable[[], None]:
    def apply() -> None:
        import app.reports as module
        source = _REPORT_SOURCE
        for name in _REPORT_FLAGS:
            source = source.replace(name, str(name == flag))
        namespace: dict[str, Any] = {}
        exec(source, namespace)  # noqa: S102
        _swap(module.DailySalesReport.run, namespace["run"])
    return apply


for _name, _flag, _hint in [
    ("reports.ignores_clock", "IGNORES_CLOCK", "run() must use the injected clock. Inject a fixed past date."),
    ("reports.wrong_window", "WRONG_WINDOW", "The repository must be asked for orders since now - 24h exactly."),
    ("reports.includes_unpaid", "INCLUDES_UNPAID", "Only PAID orders go into the report."),
    ("reports.revenue_includes_unpaid", "REVENUE_UNPAID", "Revenue sums only PAID orders' subtotals."),
    ("reports.bad_date_format", "BAD_DATE_FORMAT", "File is sales-YYYY-MM-DD.csv; subject has the same date."),
    ("reports.skip_empty_mail", "SKIP_EMPTY_MAIL", "With zero paid orders the e-mail must still be sent."),
]:
    mutant(_name, exercises=("08",), hint=_hint)(_report_mutant(_flag))

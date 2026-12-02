from dataclasses import dataclass

from app.emoji import ButtonIcons, TextEmojis


@dataclass(frozen=True)
class StarsPackage:
    """Purchasable Telegram Stars package."""

    slug: str
    name: str
    button_label: str
    price_rub: int
    price_usdt: float
    short_description: str
    features: tuple[str, ...]
    button_icon_id: str
    text_emoji: str


MIN_CUSTOM_STARS = 100
MAX_CUSTOM_STARS = 100_000
STARS_UNIT_PRICE_RUB = 1.14
_APPROX_USD_RUB = 98.0


def calculate_stars_price_rub(amount: int) -> int:
    """Calculate RUB price for Telegram Stars at 1.14 RUB/star rounded to whole rubles."""
    return round(amount * STARS_UNIT_PRICE_RUB)


def calculate_stars_price_usdt(amount: int) -> float:
    """Calculate fallback USDT price for a custom number of Telegram Stars."""
    return round(calculate_stars_price_rub(amount) / _APPROX_USD_RUB, 2)


def format_rub(amount: int) -> str:
    """Format whole RUB amount with space thousands grouping."""
    return f"{amount:,}".replace(",", " ")


_STARS_FEATURES = (
    "Моментальное зачисление на ваш аккаунт Telegram",
    "Без входа в аккаунт — достаточно только username",
    "Подходит для подарков, мини-приложений и ботов",
)

STARS_PACKAGES: tuple[StarsPackage, ...] = (
    StarsPackage(
        slug="stars_100",
        name="100 TG Stars",
        button_label="100 · 114 ₽",
        price_rub=114,
        price_usdt=1.16,
        short_description="Пополнение баланса на 100 Telegram Stars",
        features=_STARS_FEATURES,
        button_icon_id=ButtonIcons.STARS,
        text_emoji=TextEmojis.STARS_ITEM,
    ),
    StarsPackage(
        slug="stars_250",
        name="250 TG Stars",
        button_label="250 · 285 ₽",
        price_rub=285,
        price_usdt=2.91,
        short_description="Пополнение баланса на 250 Telegram Stars",
        features=_STARS_FEATURES,
        button_icon_id=ButtonIcons.STARS,
        text_emoji=TextEmojis.STARS_ITEM,
    ),
    StarsPackage(
        slug="stars_500",
        name="500 TG Stars",
        button_label="500 · 570 ₽",
        price_rub=570,
        price_usdt=5.82,
        short_description="Пополнение баланса на 500 Telegram Stars",
        features=_STARS_FEATURES,
        button_icon_id=ButtonIcons.STARS,
        text_emoji=TextEmojis.STARS_ITEM,
    ),
    StarsPackage(
        slug="stars_1000",
        name="1 000 TG Stars",
        button_label="1 000 · 1 140 ₽",
        price_rub=1140,
        price_usdt=11.63,
        short_description="Пополнение баланса на 1 000 Telegram Stars",
        features=_STARS_FEATURES,
        button_icon_id=ButtonIcons.STARS,
        text_emoji=TextEmojis.STARS_ITEM,
    ),
)

STARS_PACKAGE_BY_SLUG: dict[str, StarsPackage] = {p.slug: p for p in STARS_PACKAGES}

STARS_DEFAULT_PRODUCTS: tuple[tuple[str, str, str, float], ...] = tuple(
    (pkg.slug, pkg.name, pkg.short_description, pkg.price_usdt)
    for pkg in STARS_PACKAGES
)

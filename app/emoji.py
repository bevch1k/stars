from dataclasses import dataclass


def tg_emoji(emoji_id: str, fallback: str) -> str:
    """Format a Telegram custom emoji HTML tag."""
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


@dataclass(frozen=True)
class ButtonIcons:
    """Custom emoji IDs for inline buttons (from TgAndroidIcons)."""

    BUY: str = "5994502837327892086"       # 🎉/🛒 зелёная кнопка Купить
    OFFERS: str = "5854776233950188167"    # 🏷
    TRACKER: str = "5877485980901971030"   # 📊
    PAY: str = "5778318458802409852"       # оплата ($ в рамке)
    CHECK: str = "6005843436479975944"     # 🔁
    OPEN_APP: str = "5884343982816759327"  # ↗️ открыть приложение
    CHAT_EXAMPLE: str = "5886455371559604605"  # пример в чате
    ACCEPT: str = "5776375003280838798"    # ✅ принять
    REJECT: str = "5778527486270770928"    # ❌ отклонить
    MORE: str = "5875431869842985304"      # 🎛 дополнительно
    BACK: str = "5875082500023258804"      # ⬅️
    AI: str = "5940660740758184142"        # ИИ Подписки
    STARS_PREMIUM: str = "5875465628285931233"  # TG Stars и Premium
    STARS: str = "5920433463428650761"          # TG Stars (категория)
    STARS_ITEM: str = "6037175527846975726"     # TG Stars (пакеты)
    CUSTOM_STARS: str = "5839380580080293813"   # Своё Количество
    MY_ACCOUNT: str = "5954175920506933873"     # Мой Аккаунт
    PREMIUM: str = "5789440723292000849"        # TG Premium (категория)
    PREMIUM_ITEM: str = "5960672896060756972"   # TG Premium (пакеты)
    CLAUDE: str = "5208665212483310136"    # аватар Claude
    CHATGPT: str = "5397681122542893003"   # аватар ChatGPT
    GEMINI: str = "5206660927339924387"    # аватар Gemini
    TIER_GO: str = "5886306834410640699"   # 🆕 тариф Go / Plus
    TIER_PRO: str = "5958376256788502078"  # ⭐️ средний тариф (Pro / Plus)
    TIER_MAX: str = "5891105528356018797"  # 2-й уровень подписки (Max / Plus / AI Pro)
    TIER_ULTRA: str = "5807868868886009920"  # 👑 тариф Ultra / Pro 500


@dataclass(frozen=True)
class TextEmojis:
    """Custom emoji IDs for message texts (from NewsEmoji)."""

    WELCOME: str = tg_emoji("5456140674028019486", "⚡️")
    SPARKLE: str = tg_emoji("5325547803936572038", "✨")
    CROWN: str = tg_emoji("5217822164362739968", "👑")
    FIRE: str = tg_emoji("5424972470023104089", "🔥")
    PIN: str = tg_emoji("5397782960512444700", "📌")
    AI: str = tg_emoji("5940660740758184142", "🤖")
    STARS_PREMIUM: str = tg_emoji("5875465628285931233", "⭐️")
    STARS: str = tg_emoji("5920433463428650761", "⭐️")
    STARS_ITEM: str = tg_emoji("6037175527846975726", "⭐️")
    PREMIUM: str = tg_emoji("5789440723292000849", "💎")
    PREMIUM_ITEM: str = tg_emoji("5960672896060756972", "💎")
    CLAUDE: str = tg_emoji("5208665212483310136", "🤖")
    CHATGPT: str = tg_emoji("5397681122542893003", "🤖")
    GEMINI: str = tg_emoji("5206660927339924387", "✨")
    TIER_GO: str = tg_emoji("5382357040008021292", "🆕")
    TIER_PRO: str = tg_emoji("5456140674028019486", "⚡️")
    TIER_MAX: str = tg_emoji("5427168083074628963", "💎")
    TIER_ULTRA: str = tg_emoji("5217822164362739968", "👑")


@dataclass(frozen=True)
class CurrencyEmojis:
    """Custom emoji IDs for currencies (from GiftNews_icons)."""

    GRAM: str = tg_emoji("5325584736360375758", "💎")
    USDT: str = tg_emoji("5371101266460060340", "💵")
    TON: str = tg_emoji("5328096652278410447", "💎")
    RUB: str = tg_emoji("5364257253253756113", "🇷🇺")

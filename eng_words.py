"""Ingliz tili mini-darslari: har kuni 5 ta so'z (rasm = emoji, talaffuz, o'zbekcha)."""

WORDS = [
    # mevalar
    ("apple", "ˈæpl", "olma", "🍎"), ("banana", "bəˈnɑːnə", "banan", "🍌"), ("grapes", "ɡreɪps", "uzum", "🍇"),
    ("orange", "ˈɒrɪndʒ", "apelsin", "🍊"), ("watermelon", "ˈwɔːtəmelən", "tarvuz", "🍉"),
    # hayvonlar
    ("cat", "kæt", "mushuk", "🐱"), ("dog", "dɒɡ", "it", "🐶"), ("cow", "kaʊ", "sigir", "🐮"),
    ("horse", "hɔːs", "ot", "🐴"), ("rabbit", "ˈræbɪt", "quyon", "🐰"),
    # ranglar
    ("red", "red", "qizil", "🔴"), ("blue", "bluː", "ko'k", "🔵"), ("green", "ɡriːn", "yashil", "🟢"),
    ("yellow", "ˈjeləʊ", "sariq", "🟡"), ("black", "blæk", "qora", "⚫"),
    # sonlar
    ("one", "wʌn", "bir", "1️⃣"), ("two", "tuː", "ikki", "2️⃣"), ("three", "θriː", "uch", "3️⃣"),
    ("four", "fɔː", "to'rt", "4️⃣"), ("five", "faɪv", "besh", "5️⃣"),
    # o'yinchoqlar
    ("ball", "bɔːl", "koptok", "⚽"), ("doll", "dɒl", "qo'g'irchoq", "🪆"), ("teddy bear", "ˈtedi beə", "ayiqcha", "🧸"),
    ("kite", "kaɪt", "varrak", "🪁"), ("blocks", "blɒks", "kubiklar", "🧱"),
    # transport
    ("car", "kɑː", "mashina", "🚗"), ("bus", "bʌs", "avtobus", "🚌"), ("train", "treɪn", "poyezd", "🚂"),
    ("plane", "pleɪn", "samolyot", "✈️"), ("bike", "baɪk", "velosiped", "🚲"),
    # oila
    ("mother", "ˈmʌðə", "ona", "👩"), ("father", "ˈfɑːðə", "ota", "👨"), ("baby", "ˈbeɪbi", "chaqaloq", "👶"),
    ("grandma", "ˈɡrænmɑː", "buvi", "👵"), ("grandpa", "ˈɡrænpɑː", "bobo", "👴"),
    # tana
    ("eye", "aɪ", "ko'z", "👁️"), ("ear", "ɪə", "quloq", "👂"), ("nose", "nəʊz", "burun", "👃"),
    ("hand", "hænd", "qo'l", "✋"), ("foot", "fʊt", "oyoq", "🦶"),
    # tabiat
    ("sun", "sʌn", "quyosh", "☀️"), ("moon", "muːn", "oy", "🌙"), ("star", "stɑː", "yulduz", "⭐"),
    ("tree", "triː", "daraxt", "🌳"), ("flower", "ˈflaʊə", "gul", "🌸"),
    # ovqat
    ("bread", "bred", "non", "🍞"), ("milk", "mɪlk", "sut", "🥛"), ("egg", "eɡ", "tuxum", "🥚"),
    ("cake", "keɪk", "tort", "🎂"), ("water", "ˈwɔːtə", "suv", "💧"),
    # yana hayvonlar
    ("lion", "ˈlaɪən", "sher", "🦁"), ("elephant", "ˈelɪfənt", "fil", "🐘"), ("monkey", "ˈmʌŋki", "maymun", "🐵"),
    ("bird", "bɜːd", "qush", "🐦"), ("fish", "fɪʃ", "baliq", "🐟"),
    # uy
    ("house", "haʊs", "uy", "🏠"), ("door", "dɔː", "eshik", "🚪"), ("bed", "bed", "karavot", "🛏️"),
    ("chair", "tʃeə", "stul", "🪑"), ("book", "bʊk", "kitob", "📕"),
    # kiyim
    ("hat", "hæt", "shapka", "🧢"), ("shoes", "ʃuːz", "oyoq kiyim", "👟"), ("dress", "dres", "ko'ylak", "👗"),
    ("socks", "sɒks", "paypoq", "🧦"), ("glasses", "ˈɡlɑːsɪz", "ko'zoynak", "👓"),
    # sonlar 6–10
    ("six", "sɪks", "olti", "6️⃣"), ("seven", "ˈsevn", "yetti", "7️⃣"), ("eight", "eɪt", "sakkiz", "8️⃣"),
    ("nine", "naɪn", "to'qqiz", "9️⃣"), ("ten", "ten", "o'n", "🔟"),
    # ob-havo
    ("snow", "snəʊ", "qor", "❄️"), ("rain", "reɪn", "yomg'ir", "🌧️"), ("cloud", "klaʊd", "bulut", "☁️"),
    ("snowman", "ˈsnəʊmæn", "qor odam", "⛄"), ("rainbow", "ˈreɪnbəʊ", "kamalak", "🌈"),
    # sabzavot
    ("carrot", "ˈkærət", "sabzi", "🥕"), ("tomato", "təˈmɑːtəʊ", "pomidor", "🍅"), ("potato", "pəˈteɪtəʊ", "kartoshka", "🥔"),
    ("corn", "kɔːn", "makkajo'xori", "🌽"), ("onion", "ˈʌnjən", "piyoz", "🧅"),
    # maktab
    ("pencil", "ˈpensl", "qalam", "✏️"), ("bag", "bæɡ", "sumka", "🎒"), ("clock", "klɒk", "soat", "🕐"),
    ("phone", "fəʊn", "telefon", "📱"), ("gift", "ɡɪft", "sovg'a", "🎁"),
    # yana hayvonlar
    ("bear", "beə", "ayiq", "🐻"), ("frog", "frɒɡ", "qurbaqa", "🐸"), ("duck", "dʌk", "o'rdak", "🦆"),
    ("chicken", "ˈtʃɪkɪn", "tovuq", "🐔"), ("sheep", "ʃiːp", "qo'y", "🐑"),
]

PER_DAY = 5
DAYS = len(WORDS) // PER_DAY


def lesson(day: int):
    """1-kundan boshlab. Oxiriga yetsa, boshidan takrorlanadi."""
    i = ((max(day, 1) - 1) % DAYS) * PER_DAY
    return [{"en": w, "tr": t, "uz": u, "pic": p} for w, t, u, p in WORDS[i:i + PER_DAY]]

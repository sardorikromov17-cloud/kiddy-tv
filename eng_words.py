"""Ingliz tili mini-darslari: mavzular bo'yicha so'zlar (rasm = emoji, talaffuz, o'zbekcha).

Kunlik dars — barcha so'zlardan ketma-ket 5 tadan. Mavzular — istalgan vaqtda, 5 so'zlik qismlar.
"""

TOPICS = [
    ("fruits", "Mevalar", "🍎", [
        ("apple", "ˈæpl", "olma", "🍎"), ("banana", "bəˈnɑːnə", "banan", "🍌"), ("grapes", "ɡreɪps", "uzum", "🍇"),
        ("orange", "ˈɒrɪndʒ", "apelsin", "🍊"), ("watermelon", "ˈwɔːtəmelən", "tarvuz", "🍉"),
        ("pear", "peə", "nok", "🍐"), ("cherry", "ˈtʃeri", "olcha", "🍒"), ("strawberry", "ˈstrɔːbəri", "qulupnay", "🍓"),
        ("lemon", "ˈlemən", "limon", "🍋"), ("peach", "piːtʃ", "shaftoli", "🍑"), ("melon", "ˈmelən", "qovun", "🍈"),
        ("pineapple", "ˈpaɪnæpl", "ananas", "🍍"), ("kiwi", "ˈkiːwiː", "kivi", "🥝"), ("coconut", "ˈkəʊkənʌt", "kokos", "🥥"),
        ("mango", "ˈmæŋɡəʊ", "mango", "🥭"),
    ]),
    ("vegetables", "Sabzavotlar", "🥕", [
        ("carrot", "ˈkærət", "sabzi", "🥕"), ("tomato", "təˈmɑːtəʊ", "pomidor", "🍅"), ("potato", "pəˈteɪtəʊ", "kartoshka", "🥔"),
        ("corn", "kɔːn", "makkajo'xori", "🌽"), ("onion", "ˈʌnjən", "piyoz", "🧅"), ("cucumber", "ˈkjuːkʌmbə", "bodring", "🥒"),
        ("pepper", "ˈpepə", "qalampir", "🫑"), ("garlic", "ˈɡɑːlɪk", "sarimsoq", "🧄"), ("cabbage", "ˈkæbɪdʒ", "karam", "🥬"),
        ("mushroom", "ˈmʌʃrʊm", "qo'ziqorin", "🍄"), ("pumpkin", "ˈpʌmpkɪn", "qovoq", "🎃"), ("eggplant", "ˈeɡplɑːnt", "baqlajon", "🍆"),
    ]),
    ("pets", "Uy hayvonlari", "🐶", [
        ("cat", "kæt", "mushuk", "🐱"), ("dog", "dɒɡ", "it", "🐶"), ("cow", "kaʊ", "sigir", "🐮"),
        ("horse", "hɔːs", "ot", "🐴"), ("rabbit", "ˈræbɪt", "quyon", "🐰"), ("sheep", "ʃiːp", "qo'y", "🐑"),
        ("goat", "ɡəʊt", "echki", "🐐"), ("chicken", "ˈtʃɪkɪn", "tovuq", "🐔"), ("duck", "dʌk", "o'rdak", "🦆"),
        ("pig", "pɪɡ", "cho'chqa", "🐷"), ("donkey", "ˈdɒŋki", "eshak", "🫏"), ("mouse", "maʊs", "sichqon", "🐭"),
        ("hamster", "ˈhæmstə", "xomyak", "🐹"), ("turkey", "ˈtɜːki", "kurka", "🦃"), ("camel", "ˈkæml", "tuya", "🐫"),
    ]),
    ("wild", "Yovvoyi hayvonlar", "🦁", [
        ("lion", "ˈlaɪən", "sher", "🦁"), ("tiger", "ˈtaɪɡə", "yo'lbars", "🐯"), ("elephant", "ˈelɪfənt", "fil", "🐘"),
        ("monkey", "ˈmʌŋki", "maymun", "🐵"), ("bear", "beə", "ayiq", "🐻"), ("wolf", "wʊlf", "bo'ri", "🐺"),
        ("fox", "fɒks", "tulki", "🦊"), ("giraffe", "dʒɪˈrɑːf", "jirafa", "🦒"), ("zebra", "ˈzebrə", "zebra", "🦓"),
        ("panda", "ˈpændə", "panda", "🐼"), ("koala", "kəʊˈɑːlə", "koala", "🐨"), ("kangaroo", "ˌkæŋɡəˈruː", "kenguru", "🦘"),
        ("deer", "dɪə", "kiyik", "🦌"), ("squirrel", "ˈskwɪrəl", "olmaxon", "🐿️"), ("hedgehog", "ˈhedʒhɒɡ", "tipratikan", "🦔"),
        ("snake", "sneɪk", "ilon", "🐍"), ("crocodile", "ˈkrɒkədaɪl", "timsoh", "🐊"), ("frog", "frɒɡ", "qurbaqa", "🐸"),
    ]),
    ("birds", "Qushlar va hasharotlar", "🐦", [
        ("bird", "bɜːd", "qush", "🐦"), ("owl", "aʊl", "boyqush", "🦉"), ("eagle", "ˈiːɡl", "burgut", "🦅"),
        ("parrot", "ˈpærət", "to'tiqush", "🦜"), ("penguin", "ˈpeŋɡwɪn", "pingvin", "🐧"), ("swan", "swɒn", "oqqush", "🦢"),
        ("bee", "biː", "asalari", "🐝"), ("butterfly", "ˈbʌtəflaɪ", "kapalak", "🦋"), ("ant", "ænt", "chumoli", "🐜"),
        ("ladybug", "ˈleɪdibʌɡ", "xonqizi", "🐞"), ("spider", "ˈspaɪdə", "o'rgimchak", "🕷️"), ("snail", "sneɪl", "shilliqqurt", "🐌"),
    ]),
    ("sea", "Dengizda", "🐟", [
        ("fish", "fɪʃ", "baliq", "🐟"), ("whale", "weɪl", "kit", "🐳"), ("dolphin", "ˈdɒlfɪn", "delfin", "🐬"),
        ("shark", "ʃɑːk", "akula", "🦈"), ("octopus", "ˈɒktəpəs", "sakkizoyoq", "🐙"), ("crab", "kræb", "qisqichbaqa", "🦀"),
        ("turtle", "ˈtɜːtl", "toshbaqa", "🐢"), ("shell", "ʃel", "chig'anoq", "🐚"), ("boat", "bəʊt", "qayiq", "⛵"),
        ("wave", "weɪv", "to'lqin", "🌊"),
    ]),
    ("colors", "Ranglar", "🎨", [
        ("red", "red", "qizil", "🔴"), ("blue", "bluː", "ko'k", "🔵"), ("green", "ɡriːn", "yashil", "🟢"),
        ("yellow", "ˈjeləʊ", "sariq", "🟡"), ("black", "blæk", "qora", "⚫"), ("white", "waɪt", "oq", "⚪"),
        ("orange", "ˈɒrɪndʒ", "to'q sariq", "🟠"), ("purple", "ˈpɜːpl", "binafsha", "🟣"), ("brown", "braʊn", "jigarrang", "🟤"),
        ("pink", "pɪŋk", "pushti", "🩷"), ("grey", "ɡreɪ", "kulrang", "🩶"),
    ]),
    ("numbers", "Sonlar 1–20", "🔢", [
        ("one", "wʌn", "bir", "1️⃣"), ("two", "tuː", "ikki", "2️⃣"), ("three", "θriː", "uch", "3️⃣"),
        ("four", "fɔː", "to'rt", "4️⃣"), ("five", "faɪv", "besh", "5️⃣"), ("six", "sɪks", "olti", "6️⃣"),
        ("seven", "ˈsevn", "yetti", "7️⃣"), ("eight", "eɪt", "sakkiz", "8️⃣"), ("nine", "naɪn", "to'qqiz", "9️⃣"),
        ("ten", "ten", "o'n", "🔟"), ("eleven", "ɪˈlevn", "o'n bir", "11"), ("twelve", "twelv", "o'n ikki", "12"),
        ("thirteen", "ˌθɜːˈtiːn", "o'n uch", "13"), ("fourteen", "ˌfɔːˈtiːn", "o'n to'rt", "14"),
        ("fifteen", "ˌfɪfˈtiːn", "o'n besh", "15"), ("sixteen", "ˌsɪksˈtiːn", "o'n olti", "16"),
        ("seventeen", "ˌsevnˈtiːn", "o'n yetti", "17"), ("eighteen", "ˌeɪˈtiːn", "o'n sakkiz", "18"),
        ("nineteen", "ˌnaɪnˈtiːn", "o'n to'qqiz", "19"), ("twenty", "ˈtwenti", "yigirma", "20"),
    ]),
    ("family", "Oila va odamlar", "👪", [
        ("mother", "ˈmʌðə", "ona", "👩"), ("father", "ˈfɑːðə", "ota", "👨"), ("baby", "ˈbeɪbi", "chaqaloq", "👶"),
        ("grandma", "ˈɡrænmɑː", "buvi", "👵"), ("grandpa", "ˈɡrænpɑː", "bobo", "👴"), ("sister", "ˈsɪstə", "opa / singil", "👧"),
        ("brother", "ˈbrʌðə", "aka / uka", "👦"), ("family", "ˈfæməli", "oila", "👪"), ("friend", "frend", "do'st", "🤝"),
        ("boy", "bɔɪ", "o'g'il bola", "🧒"), ("girl", "ɡɜːl", "qiz bola", "👱‍♀️"), ("teacher", "ˈtiːtʃə", "o'qituvchi", "🧑‍🏫"),
    ]),
    ("body", "Tana a'zolari", "✋", [
        ("eye", "aɪ", "ko'z", "👁️"), ("ear", "ɪə", "quloq", "👂"), ("nose", "nəʊz", "burun", "👃"),
        ("mouth", "maʊθ", "og'iz", "👄"), ("tooth", "tuːθ", "tish", "🦷"), ("tongue", "tʌŋ", "til", "👅"),
        ("hand", "hænd", "qo'l", "✋"), ("foot", "fʊt", "oyoq panjasi", "🦶"), ("leg", "leɡ", "oyoq", "🦵"),
        ("arm", "ɑːm", "bilak", "💪"), ("head", "hed", "bosh", "🙂"), ("hair", "heə", "soch", "💇"),
        ("finger", "ˈfɪŋɡə", "barmoq", "☝️"), ("heart", "hɑːt", "yurak", "❤️"), ("brain", "breɪn", "miya", "🧠"),
        ("bone", "bəʊn", "suyak", "🦴"),
    ]),
    ("clothes", "Kiyimlar", "👕", [
        ("hat", "hæt", "shapka", "🧢"), ("shoes", "ʃuːz", "oyoq kiyim", "👟"), ("dress", "dres", "ko'ylak", "👗"),
        ("socks", "sɒks", "paypoq", "🧦"), ("glasses", "ˈɡlɑːsɪz", "ko'zoynak", "👓"), ("T-shirt", "ˈtiːʃɜːt", "futbolka", "👕"),
        ("jeans", "dʒiːnz", "jinsi shim", "👖"), ("coat", "kəʊt", "palto", "🧥"), ("scarf", "skɑːf", "sharf", "🧣"),
        ("gloves", "ɡlʌvz", "qo'lqop", "🧤"), ("boots", "buːts", "etik", "👢"), ("crown", "kraʊn", "toj", "👑"),
        ("handbag", "ˈhændbæɡ", "sumka", "👜"), ("ring", "rɪŋ", "uzuk", "💍"),
    ]),
    ("food", "Ovqat va ichimlik", "🍞", [
        ("bread", "bred", "non", "🍞"), ("milk", "mɪlk", "sut", "🥛"), ("egg", "eɡ", "tuxum", "🥚"),
        ("cake", "keɪk", "tort", "🎂"), ("water", "ˈwɔːtə", "suv", "💧"), ("cheese", "tʃiːz", "pishloq", "🧀"),
        ("meat", "miːt", "go'sht", "🥩"), ("rice", "raɪs", "guruch", "🍚"), ("soup", "suːp", "sho'rva", "🍲"),
        ("tea", "tiː", "choy", "🍵"), ("juice", "dʒuːs", "sharbat", "🧃"), ("honey", "ˈhʌni", "asal", "🍯"),
        ("ice cream", "aɪs kriːm", "muzqaymoq", "🍦"), ("candy", "ˈkændi", "konfet", "🍬"), ("cookie", "ˈkʊki", "pechenye", "🍪"),
        ("pizza", "ˈpiːtsə", "pitsa", "🍕"), ("salt", "sɔːlt", "tuz", "🧂"), ("chocolate", "ˈtʃɒklət", "shokolad", "🍫"),
    ]),
    ("home", "Uy va jihozlar", "🏠", [
        ("house", "haʊs", "uy", "🏠"), ("door", "dɔː", "eshik", "🚪"), ("bed", "bed", "karavot", "🛏️"),
        ("chair", "tʃeə", "stul", "🪑"), ("window", "ˈwɪndəʊ", "deraza", "🪟"), ("lamp", "læmp", "chiroq", "💡"),
        ("key", "kiː", "kalit", "🔑"), ("mirror", "ˈmɪrə", "ko'zgu", "🪞"), ("sofa", "ˈsəʊfə", "divan", "🛋️"),
        ("bath", "bɑːθ", "vanna", "🛁"), ("soap", "səʊp", "sovun", "🧼"), ("toothbrush", "ˈtuːθbrʌʃ", "tish cho'tkasi", "🪥"),
        ("cup", "kʌp", "piyola", "☕"), ("spoon", "spuːn", "qoshiq", "🥄"), ("knife", "naɪf", "pichoq", "🔪"),
        ("plate", "pleɪt", "likopcha", "🍽️"), ("TV", "ˌtiːˈviː", "televizor", "📺"), ("broom", "bruːm", "supurgi", "🧹"),
    ]),
    ("toys", "O'yinchoqlar", "🧸", [
        ("ball", "bɔːl", "koptok", "⚽"), ("doll", "dɒl", "qo'g'irchoq", "🪆"), ("teddy bear", "ˈtedi beə", "ayiqcha", "🧸"),
        ("kite", "kaɪt", "varrak", "🪁"), ("blocks", "blɒks", "kubiklar", "🧱"), ("balloon", "bəˈluːn", "sharik", "🎈"),
        ("puzzle", "ˈpʌzl", "boshqotirma", "🧩"), ("robot", "ˈrəʊbɒt", "robot", "🤖"), ("drum", "drʌm", "baraban", "🥁"),
        ("video game", "ˈvɪdiəʊ ɡeɪm", "kompyuter o'yini", "🎮"), ("yo-yo", "ˈjəʊjəʊ", "yo-yo", "🪀"), ("dice", "daɪs", "zar", "🎲"),
    ]),
    ("transport", "Transport", "🚗", [
        ("car", "kɑː", "mashina", "🚗"), ("bus", "bʌs", "avtobus", "🚌"), ("train", "treɪn", "poyezd", "🚂"),
        ("plane", "pleɪn", "samolyot", "✈️"), ("bike", "baɪk", "velosiped", "🚲"), ("ship", "ʃɪp", "kema", "🚢"),
        ("truck", "trʌk", "yuk mashinasi", "🚚"), ("taxi", "ˈtæksi", "taksi", "🚕"), ("helicopter", "ˈhelɪkɒptə", "vertolyot", "🚁"),
        ("rocket", "ˈrɒkɪt", "raketa", "🚀"), ("tractor", "ˈtræktə", "traktor", "🚜"), ("police car", "pəˈliːs kɑː", "politsiya mashinasi", "🚓"),
        ("ambulance", "ˈæmbjələns", "tez yordam", "🚑"), ("fire truck", "ˈfaɪə trʌk", "o't o'chirish mashinasi", "🚒"),
        ("scooter", "ˈskuːtə", "samokat", "🛴"),
    ]),
    ("nature", "Tabiat va ob-havo", "🌳", [
        ("sun", "sʌn", "quyosh", "☀️"), ("moon", "muːn", "oy", "🌙"), ("star", "stɑː", "yulduz", "⭐"),
        ("tree", "triː", "daraxt", "🌳"), ("flower", "ˈflaʊə", "gul", "🌸"), ("snow", "snəʊ", "qor", "❄️"),
        ("rain", "reɪn", "yomg'ir", "🌧️"), ("cloud", "klaʊd", "bulut", "☁️"), ("snowman", "ˈsnəʊmæn", "qor odam", "⛄"),
        ("rainbow", "ˈreɪnbəʊ", "kamalak", "🌈"), ("mountain", "ˈmaʊntən", "tog'", "⛰️"), ("fire", "ˈfaɪə", "olov", "🔥"),
        ("leaf", "liːf", "barg", "🍃"), ("wind", "wɪnd", "shamol", "🌬️"), ("beach", "biːtʃ", "sohil", "🏖️"),
        ("earth", "ɜːθ", "Yer sayyorasi", "🌍"),
    ]),
    ("school", "Maktab", "🎒", [
        ("book", "bʊk", "kitob", "📕"), ("pencil", "ˈpensl", "qalam", "✏️"), ("backpack", "ˈbækpæk", "ryukzak", "🎒"),
        ("clock", "klɒk", "soat", "🕐"), ("phone", "fəʊn", "telefon", "📱"), ("gift", "ɡɪft", "sovg'a", "🎁"),
        ("pen", "pen", "ruchka", "🖊️"), ("ruler", "ˈruːlə", "chizg'ich", "📏"), ("scissors", "ˈsɪzəz", "qaychi", "✂️"),
        ("notebook", "ˈnəʊtbʊk", "daftar", "📓"), ("computer", "kəmˈpjuːtə", "kompyuter", "💻"), ("paint", "peɪnt", "bo'yoq", "🎨"),
        ("school", "skuːl", "maktab", "🏫"), ("letter", "ˈletə", "xat", "✉️"),
    ]),
    ("jobs", "Kasblar", "🧑‍⚕️", [
        ("doctor", "ˈdɒktə", "shifokor", "🧑‍⚕️"), ("chef", "ʃef", "oshpaz", "🧑‍🍳"), ("farmer", "ˈfɑːmə", "fermer", "🧑‍🌾"),
        ("police officer", "pəˈliːs ˈɒfɪsə", "politsiyachi", "👮"), ("firefighter", "ˈfaɪəfaɪtə", "o't o'chiruvchi", "🧑‍🚒"),
        ("pilot", "ˈpaɪlət", "uchuvchi", "🧑‍✈️"), ("artist", "ˈɑːtɪst", "rassom", "🧑‍🎨"), ("singer", "ˈsɪŋə", "qo'shiqchi", "🧑‍🎤"),
        ("builder", "ˈbɪldə", "quruvchi", "👷"), ("astronaut", "ˈæstrənɔːt", "kosmonavt", "🧑‍🚀"),
        ("student", "ˈstjuːdnt", "o'quvchi", "🧑‍🎓"), ("king", "kɪŋ", "podshoh", "🤴"),
    ]),
    ("actions", "Harakatlar", "🏃", [
        ("run", "rʌn", "yugurmoq", "🏃"), ("walk", "wɔːk", "yurmoq", "🚶"), ("swim", "swɪm", "suzmoq", "🏊"),
        ("jump", "dʒʌmp", "sakramoq", "🤸"), ("dance", "dɑːns", "raqs tushmoq", "💃"), ("sing", "sɪŋ", "kuylamoq", "🎤"),
        ("eat", "iːt", "yemoq", "😋"), ("drink", "drɪŋk", "ichmoq", "🥤"), ("sleep", "sliːp", "uxlamoq", "😴"),
        ("read", "riːd", "o'qimoq", "📖"), ("write", "raɪt", "yozmoq", "✍️"), ("draw", "drɔː", "chizmoq", "🖍️"),
        ("play", "pleɪ", "o'ynamoq", "🎯"), ("cry", "kraɪ", "yig'lamoq", "😭"), ("laugh", "lɑːf", "kulmoq", "😂"),
        ("wash", "wɒʃ", "yuvmoq", "🧽"), ("cook", "kʊk", "ovqat pishirmoq", "🍳"), ("listen", "ˈlɪsn", "tinglamoq", "🎧"),
        ("think", "θɪŋk", "o'ylamoq", "🤔"), ("climb", "klaɪm", "tirmashmoq", "🧗"),
    ]),
    ("feelings", "His-tuyg'u va sifatlar", "😀", [
        ("happy", "ˈhæpi", "xursand", "😀"), ("sad", "sæd", "xafa", "😢"), ("angry", "ˈæŋɡri", "jahldor", "😠"),
        ("tired", "ˈtaɪəd", "charchagan", "🥱"), ("scared", "skeəd", "qo'rqqan", "😱"), ("hungry", "ˈhʌŋɡri", "och", "🤤"),
        ("hot", "hɒt", "issiq", "🥵"), ("cold", "kəʊld", "sovuq", "🥶"), ("big", "bɪɡ", "katta", "🐘"),
        ("small", "smɔːl", "kichik", "🐜"), ("fast", "fɑːst", "tez", "⚡"), ("slow", "sləʊ", "sekin", "🐌"),
        ("sick", "sɪk", "kasal", "🤒"), ("funny", "ˈfʌni", "kulgili", "🤡"), ("beautiful", "ˈbjuːtɪfl", "chiroyli", "🌺"),
        ("strong", "strɒŋ", "kuchli", "🏋️"),
    ]),
    ("shapes", "Shakllar", "🔺", [
        ("circle", "ˈsɜːkl", "doira", "⭕"), ("square", "skweə", "kvadrat", "🟥"), ("triangle", "ˈtraɪæŋɡl", "uchburchak", "🔺"),
        ("star", "stɑː", "yulduz", "⭐"), ("heart", "hɑːt", "yurak", "❤️"), ("diamond", "ˈdaɪəmənd", "romb", "🔷"),
        ("oval", "ˈəʊvl", "oval", "🥚"), ("rectangle", "ˈrektæŋɡl", "to'rtburchak", "▬"),
    ]),
    ("seasons", "Fasllar va vaqt", "🍂", [
        ("spring", "sprɪŋ", "bahor", "🌷"), ("summer", "ˈsʌmə", "yoz", "🏝️"), ("autumn", "ˈɔːtəm", "kuz", "🍂"),
        ("winter", "ˈwɪntə", "qish", "☃️"), ("morning", "ˈmɔːnɪŋ", "ertalab", "🌅"), ("night", "naɪt", "tun", "🌃"),
        ("day", "deɪ", "kun", "🌞"), ("birthday", "ˈbɜːθdeɪ", "tug'ilgan kun", "🥳"), ("holiday", "ˈhɒlədeɪ", "bayram", "🎉"),
        ("New Year", "njuː jɪə", "Yangi yil", "🎄"),
    ]),
    ("phrases", "Salomlashish va iboralar", "👋", [
        ("Hello!", "həˈləʊ", "Salom!", "👋"), ("Good morning!", "ɡʊd ˈmɔːnɪŋ", "Xayrli tong!", "🌄"),
        ("Good night!", "ɡʊd naɪt", "Xayrli tun!", "🛌"), ("Thank you!", "θæŋk juː", "Rahmat!", "🙏"),
        ("Please", "pliːz", "Iltimos", "🥺"), ("Sorry!", "ˈsɒri", "Kechirasiz!", "😔"), ("Yes", "jes", "Ha", "👍"),
        ("No", "nəʊ", "Yo'q", "👎"), ("Goodbye!", "ɡʊdˈbaɪ", "Xayr!", "🙋"), ("I love you", "aɪ lʌv juː", "Seni yaxshi ko'raman", "💖"),
        ("How are you?", "haʊ ɑː juː", "Qalaysan?", "❓"), ("I am fine", "aɪ æm faɪn", "Yaxshiman", "😊"),
        ("Happy birthday!", "ˈhæpi ˈbɜːθdeɪ", "Tug'ilgan kuning bilan!", "🎈"), ("Well done!", "wel dʌn", "Barakalla!", "🏆"),
        ("Let's play!", "lets pleɪ", "Keling, o'ynaymiz!", "🤾"),
    ]),
]

PER_DAY = 5

# Kunlik dars uchun barcha so'zlar (takrorsiz)
WORDS = []
_seen = set()
for _k, _t, _i, _ws in TOPICS:
    for _w in _ws:
        if _w[0] not in _seen:
            _seen.add(_w[0])
            WORDS.append(_w)
DAYS = (len(WORDS) + PER_DAY - 1) // PER_DAY


def _out(ws):
    return [{"en": w, "tr": t, "uz": u, "pic": p} for w, t, u, p in ws]


def lesson(day: int):
    """1-kundan boshlab. Oxiriga yetsa, boshidan takrorlanadi."""
    i = ((max(day, 1) - 1) % DAYS) * PER_DAY
    return _out(WORDS[i:i + PER_DAY])


def topic(key: str):
    return next((t for t in TOPICS if t[0] == key), None)


def topic_parts(key: str) -> int:
    t = topic(key)
    return (len(t[3]) + PER_DAY - 1) // PER_DAY if t else 0


def topic_lesson(key: str, part: int):
    t = topic(key)
    if not t or not 1 <= part <= topic_parts(key):
        return None
    return _out(t[3][(part - 1) * PER_DAY:part * PER_DAY])

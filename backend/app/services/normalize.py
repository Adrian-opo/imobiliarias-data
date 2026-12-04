"""
Normalization helpers for property data.

Parses raw text scraped from portals into structured values.
"""
import re
import unicodedata
from typing import Optional


def clean_text(text: Optional[str]) -> Optional[str]:
    """Remove extra whitespace, newlines, and trim."""
    if not text:
        return None
    text = re.sub(r'\s+', ' ', text)
    stripped = text.strip()
    return stripped if stripped else None


def normalize_price(text: Optional[str]) -> Optional[float]:
    """
    Extract a numeric price from text like 'R$ 450.000,00' or '450000'.
    Returns value in BRL (float).
    """
    if not text:
        return None
    # Remove currency symbols and text
    text = text.replace('R$', '').replace('$', '').strip()
    # Remove leading non-numeric text (like "Valor:", "Preço:", etc.)
    text = re.sub(r'^[^\d]+', '', text).strip()
    if not text:
        return None
    # Handle Brazilian format: 1.234,56 -> 1234.56
    # First check if there's a comma (Brazilian centavo separator)
    if ',' in text:
        # Remove dots (thousand separators), replace comma with dot
        text = text.replace('.', '').replace(',', '.')
        try:
            return float(text)
        except (ValueError, TypeError):
            return None

    # No comma — could be US format (1234.56), or Brazilian without cents (1.234)
    # If there's a dot and more than 3 digits after it, it's a decimal
    dot_parts = text.split('.')
    if len(dot_parts) == 2 and len(dot_parts[1]) <= 2:
        # Likely a decimal like 1500.50
        text = re.sub(r'[^\d.]', '', text)
        try:
            return float(text)
        except (ValueError, TypeError):
            return None

    # Remove dots (thousands separators) entirely, parse as integer
    text = text.replace('.', '')
    text = re.sub(r'[^\d]', '', text)
    try:
        return float(text)
    except (ValueError, TypeError):
        return None


def normalize_area(text: Optional[str]) -> Optional[float]:
    """
    Extract area in m² from text like '150 m²' or '150'.
    """
    if not text:
        return None
    # Try to find number before m², m2, mt, etc.
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*(?:m[²2]|mts?|metros?\s*quadrados?)', text, re.IGNORECASE)
    if m:
        val_str = m.group(1).replace(',', '.')
        try:
            return float(val_str)
        except ValueError:
            pass
    # Fallback: just try to extract a number
    numbers = re.findall(r'\d+(?:[.,]\d+)?', text)
    if numbers:
        try:
            return float(numbers[0].replace(',', '.'))
        except ValueError:
            pass
    return None


def normalize_business_type(text: Optional[str]) -> Optional[str]:
    """
    Normalize to 'sale' or 'rent' from Portuguese text.
    """
    if not text:
        return None
    text = text.lower().strip()
    if any(w in text for w in ['venda', 'comprar', 'vende', 'compra', 'sale']):
        return 'sale'
    if any(w in text for w in ['aluguel', 'alugar', 'locação', 'locacao', 'rent']):
        return 'rent'
    return None


def normalize_property_type(text: Optional[str]) -> str:
    """
    Map Portuguese property type strings to canonical types.

    Uses two strategies:
    1. Checks if the full text contains any known type keyword
    2. As fallback, checks if the first word of the text matches a type
    """
    if not text:
        return 'outro'
    text = text.lower().strip()

    mapping = {
        'casa': 'casa',
        'residência': 'casa',
        'residencia': 'casa',
        'apartamento': 'apartamento',
        'apto': 'apartamento',
        'kitnet': 'apartamento',
        'kitinete': 'apartamento',
        'flat': 'apartamento',
        'cobertura': 'apartamento',
        'studio': 'apartamento',
        'terreno': 'terreno',
        'lote': 'terreno',
        'loteamento': 'terreno',
        'sobrado': 'sobrado',
        'comercial': 'comercial',
        'ponto comercial': 'comercial',
        'loja': 'comercial',
        'salão': 'comercial',
        'salao': 'comercial',
        'prédio': 'comercial',
        'predio': 'comercial',
        'imóvel comercial': 'comercial',
        'comércio': 'comercial',
        'comercio': 'comercial',
        'ponto': 'comercial',
        'sala': 'sala',
        'escritório': 'sala',
        'escritorio': 'sala',
        'barracão': 'barracao',
        'barracao': 'barracao',
        'galpão': 'barracao',
        'galpao': 'barracao',
        'chácara': 'chacara',
        'chacara': 'chacara',
        'sítio': 'sitio',
        'sitio': 'sitio',
        'fazenda': 'fazenda',
        'área rural': 'chacara',
        'area rural': 'chacara',
        'rural': 'chacara',
        'gleba': 'chacara',
    }
    # Strategy 1: keyword que aparece primeiro no texto (empate: a mais longa).
    # Ex.: "Apartamento no bairro Casa Preta" -> apartamento; "Fazenda em área rural" -> fazenda.
    best = None
    for key, val in mapping.items():
        m = re.search(r'(?<![a-zà-ÿ])' + re.escape(key), text)
        if m:
            cand = (m.start(), -len(key), val)
            if best is None or cand < best:
                best = cand
    if best:
        return best[2]
    # Strategy 2: first word matches a keyword
    first_word = text.split()[0] if text.split() else ''
    if first_word in mapping:
        return mapping[first_word]
    return 'outro'


# Palavras que chegam sem acento quando o bairro vem de slug de URL
# ("nova-brasilia", "jardim-aurelio-bernardi"). Aplicado palavra a palavra.
_ACCENT_WORDS = {
    "sao": "São", "brasilia": "Brasília", "aurelio": "Aurélio", "urupa": "Urupá", "jotao": "Jotão",
    "teixeirao": "Teixeirão", "cristovao": "Cristóvão", "bras": "Brás", "joao": "João", "jose": "José",
    "fatima": "Fátima", "area": "Área", "parana": "Paraná", "esperanca": "Esperança",
    "conceicao": "Conceição", "vitoria": "Vitória", "acai": "Açaí", "rondonia": "Rondônia",
    "uniao": "União", "valparaiso": "Valparaíso", "milao": "Milão", "antonio": "Antônio",
    "sebastiao": "Sebastião", "amazonia": "Amazônia", "juscelino": "Juscelino", "chacaras": "Chácaras",
    "chacara": "Chácara", "sitio": "Sítio", "paraiso": "Paraíso", "residencia": "Residência",
    "jardins": "Jardins", "ipes": "Ipês", "ipe": "Ipê", "orquideas": "Orquídeas", "araras": "Araras",
    "ouro": "Ouro", "triangulo": "Triângulo", "pioneiros": "Pioneiros", "aguas": "Águas",
    "lirio": "Lírio", "cerejeiras": "Cerejeiras", "itapua": "Itapuã", "jequitiba": "Jequitibá",
}


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


_NUMBER_WORDS = {
    "um": "1", "dois": "2", "tres": "3", "quatro": "4", "cinco": "5", "seis": "6",
    "sete": "7", "oito": "8", "nove": "9", "dez": "10",
}


def neighborhood_key(text: str) -> str:
    """Chave para agrupar variações do mesmo bairro (acentos, caixa, hífens, prefixo
    "Bairro", "Park"/"Parque", "Dois"/"02"/"2", "de Ji"/"de Ji-Paraná")."""
    t = strip_accents(text or "").lower().replace("-", " ")
    t = re.sub(r"\bji\s*parana\b", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+(de|do|da)\s+ji$", "", t)          # "Área Rural de Ji" (cortado)
    t = re.sub(r"^bairro:?\s+(?=\S)", "", t)            # "Bairro Centro" -> "centro"
    t = re.sub(r"^park\b", "parque", t)                  # "Park São Pedro" -> "parque sao pedro"
    words = [_NUMBER_WORDS.get(w, w) for w in t.split()]
    words = [w.lstrip("0") or "0" if w.isdigit() else w for w in words]  # "02" -> "2"
    t = " ".join(words)
    return re.sub(r"\s+(de|do|da)$", "", t)


def normalize_neighborhood(text: Optional[str]) -> Optional[str]:
    """
    Clean and normalize neighborhood/location text.

    - Removes 'Bairro:' prefix
    - Removes trailing district/city info
    - Capitalizes properly (first letter uppercase, rest lowercase, 'de'/'da'/'do' lowercase)
    - Strips whitespace
    """
    if not text:
        return None
    text = text.strip()
    # Remove "Bairro:" prefix
    text = re.sub(r'^Bairro:\s*', '', text, flags=re.IGNORECASE)
    # Remove leading "em " if present
    text = re.sub(r'^em\s+', '', text, flags=re.IGNORECASE)
    # Remove leading article if followed by uppercase word
    text = re.sub(r'^[ao]\s+', '', text, flags=re.IGNORECASE)
    # Remove " - Xº Distrito" (with hyphen) OR " Xº Distrito" (without hyphen)
    text = re.sub(r'\s*-?\s*\d+[º°]\s*Distrito.*', '', text, flags=re.IGNORECASE)
    # Remove trailing " - CityName"
    text = re.sub(r'\s*-\s*[A-Za-zÀ-ÿ-]+\s*$', '', text)
    text = text.strip()
    if not text or len(text) < 3:
        return None

    # Manual title case (keep articles/prepositions lowercase)
    words = text.split()
    lower_words = {"de", "da", "do", "das", "dos", "em", "na", "no", "nas", "nos", "e", "a", "o"}
    result = []
    roman = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "br", "ro"}
    for i, w in enumerate(words):
        if w.lower() in roman and i > 0:
            result.append(w.upper())
            continue
        if w.lower() in _ACCENT_WORDS:
            result.append(_ACCENT_WORDS[w.lower()])
            continue
        if i == 0 or w.lower() not in lower_words:
            result.append(w[0].upper() + w[1:].lower() if len(w) > 1 else w.upper())
        else:
            result.append(w.lower())
    out = " ".join(result)
    out = re.sub(r"\bJi[\s-]+Paran[aá]\b", "Ji-Paraná", out, flags=re.I)
    return out


def extract_bedrooms(text: Optional[str]) -> Optional[int]:
    """
    Extract number of bedrooms from description or title text.
    """
    if not text:
        return None
    patterns = [
        r'(\d+)\s*(?:quarto|quartos|dormitórios?|dormitorios?|suítes?|suites?|bedroom)',
        r'(\d+)\s*quartos',
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                pass
    return None


def compute_content_hash(
    price: Optional[float],
    title: Optional[str],
    description: Optional[str],
    neighborhood: Optional[str],
    bedrooms: Optional[int],
    bathrooms: Optional[int],
    garage_spaces: Optional[int],
    total_area: Optional[float],
) -> str:
    """Compute SHA-256 hash of key fields for change detection."""
    import hashlib
    raw = '|'.join(str(v) for v in [
        price, title, description, neighborhood,
        bedrooms, bathrooms, garage_spaces, total_area,
    ])
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def parse_int(value) -> Optional[int]:
    """Converte '3', 3, 3.0, '3 quartos' em int; 0/negativos/vazios viram None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        iv = int(value)
        return iv if iv > 0 else None
    m = re.search(r'\d+', str(value))
    if not m:
        return None
    iv = int(m.group(0))
    return iv if iv > 0 else None


def parse_float(value) -> Optional[float]:
    """Converte números/strings ('1.234,56', '300.00', 'R$ 1.200') em float > 0."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    v = normalize_price(str(value))
    return v if v and v > 0 else None


def parse_area(value) -> Optional[float]:
    """Área em m²: aceita '300,00 m²', '1.200 m²', 300. Retorna None se 0."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    text = str(value).strip()
    m = re.search(r'(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)', text)
    if not m:
        return None
    num = m.group(1)
    if re.fullmatch(r'\d{1,3}(?:\.\d{3})+(?:,\d+)?', num):
        num = num.replace('.', '').replace(',', '.')
    else:
        num = num.replace(',', '.')
    try:
        val = float(num)
    except ValueError:
        return None
    return val if val > 0 else None


# Grafia oficial (IBGE) das cidades da região, indexada por chave sem acento/pontuação.
KNOWN_RO_CITIES = {
    'ouro preto do oeste': 'Ouro Preto do Oeste',
    'alvorada do oeste': "Alvorada d'Oeste",
    'machadinho do oeste': "Machadinho d'Oeste",
    'espigao do oeste': "Espigão d'Oeste",
    'alta floresta do oeste': "Alta Floresta d'Oeste",
    'santa luzia do oeste': "Santa Luzia d'Oeste",
    'nova brasilandia do oeste': "Nova Brasilândia d'Oeste",
    'sao felipe do oeste': "São Felipe d'Oeste",
    'presidente medici': 'Presidente Médici',
    'ariquemes': 'Ariquemes',
    'cacoal': 'Cacoal',
    'porto velho': 'Porto Velho',
    'vilhena': 'Vilhena',
    'jaru': 'Jaru',
    'urupa': 'Urupá',
    'teixeiropolis': 'Teixeirópolis',
    'vale do paraiso': 'Vale do Paraíso',
    'ministro andreazza': 'Ministro Andreazza',
    'rolim de moura': 'Rolim de Moura',
    'pimenta bueno': 'Pimenta Bueno',
    'sao francisco do guapore': 'São Francisco do Guaporé',
    'governador jorge teixeira': 'Governador Jorge Teixeira',
    'nova mamore': 'Nova Mamoré',
    'mirante da serra': 'Mirante da Serra',
    'nova uniao': 'Nova União',
    'theobroma': 'Theobroma',
    'vale do anari': 'Vale do Anari',
    'monte negro': 'Monte Negro',
    'cujubim': 'Cujubim',
    'castanheiras': 'Castanheiras',
    'sao miguel do guapore': 'São Miguel do Guaporé',
    'seringueiras': 'Seringueiras',
    'guajara mirim': 'Guajará-Mirim',
}


def normalize_city(text: Optional[str]) -> Optional[str]:
    """Normaliza nomes de cidade comuns da região ('JI PARANA', 'ji-parana-ro' -> 'Ji-Paraná')."""
    if not text:
        return None
    t = clean_text(text) or ''
    t = re.sub(r'\s*[/-]\s*RO\s*$', '', t, flags=re.IGNORECASE).strip()
    import unicodedata
    key = unicodedata.normalize('NFD', t.lower())
    key = ''.join(c for c in key if unicodedata.category(c) != 'Mn')
    key = re.sub(r'[^a-z]+', ' ', key).strip()
    # "D'oeste", "D`oeste", "doeste", "do Oeste" -> mesma chave
    key = re.sub(r'\b(?:d oeste|doeste|do oeste)\b', 'do oeste', key)
    if re.search(r'\bji parana\b', key):  # "Nova Brasília - Ji-Paraná" etc.
        return 'Ji-Paraná'
    if key in KNOWN_RO_CITIES:
        return KNOWN_RO_CITIES[key]
    return ' '.join(w.capitalize() if w.lower() not in {'de', 'do', 'da'} else w.lower() for w in t.split()) or None


def make_property(
    *,
    source_property_id: str,
    source_url: str,
    business_type: Optional[str],
    property_type: Optional[str],
    title: Optional[str] = None,
    description: Optional[str] = None,
    price=None,
    condominium_fee=None,
    iptu=None,
    city: Optional[str] = None,
    state: str = 'RO',
    neighborhood: Optional[str] = None,
    address_text: Optional[str] = None,
    bedrooms=None,
    suites=None,
    bathrooms=None,
    garage_spaces=None,
    total_area=None,
    built_area=None,
    land_area=None,
    latitude=None,
    longitude=None,
    images: Optional[list] = None,
) -> Optional[dict]:
    """
    Monta o dicionário normalizado padrão (o mesmo que `upsert_property` recebe),
    limpando tipos, deduplicando imagens e calculando o content_hash.
    Retorna None se faltar o mínimo (id, url, finalidade).
    """
    if not source_property_id or not source_url or business_type not in ('sale', 'rent'):
        return None
    ptype = property_type if property_type in {
        'casa', 'apartamento', 'terreno', 'sobrado', 'comercial', 'sala',
        'barracao', 'chacara', 'sitio', 'fazenda', 'outro'
    } else normalize_property_type(property_type)

    seen: set[str] = set()
    imgs: list[dict] = []
    for img in images or []:
        url = img.get('url') if isinstance(img, dict) else img
        if not url or not isinstance(url, str) or not url.startswith('http') or url in seen:
            continue
        seen.add(url)
        imgs.append({'url': url, 'position': len(imgs)})

    price_v = parse_float(price)
    total = parse_area(total_area)
    built = parse_area(built_area)
    land = parse_area(land_area)
    beds = parse_int(bedrooms)
    baths = parse_int(bathrooms)
    garage = parse_int(garage_spaces)
    title_c = clean_text(title)
    desc = description.strip() if isinstance(description, str) and description.strip() else None
    hood = normalize_neighborhood(neighborhood) if neighborhood else None

    return {
        'source_property_id': str(source_property_id),
        'source_url': source_url,
        'business_type': business_type,
        'property_type': ptype,
        'title': title_c[:500] if title_c else None,
        'description': desc,
        'price': price_v,
        'condominium_fee': parse_float(condominium_fee),
        'iptu': parse_float(iptu),
        'city': normalize_city(city) or 'Ji-Paraná',
        'state': (state or 'RO')[:2].upper(),
        'neighborhood': hood,
        'address_text': clean_text(address_text),
        'bedrooms': beds,
        'suites': parse_int(suites),
        'bathrooms': baths,
        'garage_spaces': garage,
        'total_area': total or built or land,
        'built_area': built,
        'land_area': land,
        'latitude': latitude if isinstance(latitude, (int, float)) and latitude else None,
        'longitude': longitude if isinstance(longitude, (int, float)) and longitude else None,
        'published_at_source': None,
        'images': imgs,
        'content_hash': compute_content_hash(
            price=price_v, title=title_c, description=desc, neighborhood=hood,
            bedrooms=beds, bathrooms=baths, garage_spaces=garage, total_area=total or built or land,
        ),
    }


_SMALL_WORDS = {"a", "à", "ao", "as", "às", "com", "da", "das", "de", "do", "dos", "e", "em",
                "na", "nas", "no", "nos", "o", "os", "ou", "para", "por", "sem", "um", "uma"}


def smart_title(text: Optional[str]) -> Optional[str]:
    """'CASA À VENDA NO BAIRRO URUPÁ, JI-PARANÁ' -> 'Casa à Venda no Bairro Urupá, Ji-Paraná'.
    Só altera textos totalmente em maiúsculas (ou minúsculas)."""
    text = clean_text(text)
    if not text:
        return text
    letters = [c for c in text if c.isalpha()]
    if letters and not (all(c.isupper() for c in letters) or all(c.islower() for c in letters)):
        return text
    words = []
    for i, w in enumerate(text.lower().split(" ")):
        if i > 0 and w in _SMALL_WORDS:
            words.append(w)
        elif w.strip(",.;:-–!?()") in {"ii", "iii", "iv", "vi", "ro", "br", "apto"} and i > 0:
            words.append(w.upper() if w.strip(",.;:-–!?()") != "apto" else w.capitalize())
        else:
            words.append("-".join(p[:1].upper() + p[1:] for p in w.split("-")))
    return " ".join(words)

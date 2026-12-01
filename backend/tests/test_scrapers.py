"""
Testes dos scrapers: registro/resolução e parsers (com HTML sintético mínimo,
reproduzindo a estrutura real de cada plataforma — sem acesso à rede).
"""
import uuid

import pytest

from app.scrapers.base import BaseScraper
from app.scrapers.registry import find_scraper_for, get_all_scrapers, get_scraper

EXPECTED = {
    "jardins": "Imobzi", "nogueira": "Imobzi", "valentim": "Imobzi", "dias": "Imobzi",
    "achou": "Imobibrasil", "calixto": "Imobibrasil", "g3": "Imobibrasil",
    "city": "Union", "investt": "Union",
    "arrimo": "Imonov", "habitare": "Imonov",
    "nova_opcao": "Apre.me", "sadeq": "Loft",
    "porto_real": "Proprio",
}


def test_all_scrapers_registered():
    registry = get_all_scrapers()
    for key in EXPECTED:
        assert key in registry, f"scraper {key} não registrado"


@pytest.mark.parametrize("key,platform", EXPECTED.items())
def test_scraper_interface_and_platform(key, platform):
    cls = get_scraper(key)
    assert issubclass(cls, BaseScraper)
    assert cls.platform == platform
    assert cls.domains, "cada scraper precisa declarar seus domínios"
    inst = cls(uuid.uuid4(), cls.default_url or "https://example.com")
    for method in ("scrape_listings", "scrape_detail", "normalize"):
        assert callable(getattr(inst, method))


@pytest.mark.parametrize("name,url,key", [
    ("Jardins Imobiliaria", "https://www.jardinsimobiliaria.com.br", "jardins"),
    ("Arrimo Imoveis", "https://arrimoimoveis.com.br", "arrimo"),
    ("Porto Real", "https://www.portorealapp.com.br", "porto_real"),
    ("Sadeq Imoveis", "https://sadeqimoveis.com.br/", "sadeq"),
])
def test_resolution_by_domain(name, url, key):
    assert find_scraper_for(name, url) is get_scraper(key)


def test_unknown_source_has_no_scraper():
    # Antes, Bruno Silvério (Ouro Preto, plataforma "Imobibrasil") caía no scraper
    # da Achou e duplicava os imóveis dela.
    assert find_scraper_for("Bruno Silverio", "https://brunosilveriocorretor.com.br") is None


# ---------------------------------------------------------------- Imonov ---
IMONOV_DETAIL = """
<html><head>
<meta property="og:title" content="Casa 3 Quartos à Venda - Centro - Arrimo Imóveis">
<meta name="description" content="Linda casa&lt;br&gt;com quintal">
<meta property="og:image" content="https://si9dados3.com.br/fotos/arrimo/1_thumb.jpg">
</head><body>
<div>Código: 608</div><div>R$ 350.000,00</div>
<div>Quartos:</div><div>3</div><div>Banheiros:</div><div>2</div><div>Vagas Garagem:</div><div>1</div>
<div>Área do Terreno 300,00</div>
<img src="https://si9dados3.com.br/fotos/arrimo/2.jpg">
<h2>Imóveis relacionados</h2>
<div>R$ 99.000,00 Quartos: 9</div><img src="https://si9dados3.com.br/fotos/arrimo/outro.jpg">
</body></html>
"""


def test_imonov_detail_ignores_related():
    from app.scrapers.platforms.imonov import parse_detail
    d = parse_detail(IMONOV_DETAIL, "https://x/imovel/venda/casa/ji-parana-ro/centro/casa/608")
    assert d["price"] == "350.000,00"
    assert d["bedrooms"] == "3" and d["bathrooms"] == "2" and d["garage"] == "1"
    assert d["land_area"] == "300,00"
    assert d["title"] == "Casa 3 Quartos à Venda - Centro"
    assert "outro.jpg" not in " ".join(d["images"])
    assert d["images"][0].endswith("/1.jpg")


def test_imonov_normalize_uses_url_parts():
    cls = get_scraper("arrimo")
    s = cls(uuid.uuid4(), cls.default_url)
    out = s.normalize({
        "id": "608", "url": "https://www.arrimoimoveis.com.br/imovel/venda/casa/ji-parana-ro/jardim-aurelio-bernardi/x/608",
        "business": "sale", "type_slug": "casa", "city_slug": "ji-parana-ro",
        "hood_slug": "jardim-aurelio-bernardi", "price": "350.000,00", "bedrooms": "3",
    })
    assert out["city"] == "Ji-Paraná"
    assert out["neighborhood"].lower().startswith("jardim aur")
    assert out["price"] == 350000.0 and out["bedrooms"] == 3
    assert out["property_type"] == "casa" and out["business_type"] == "sale"


# ---------------------------------------------------------------- Apre.me ---
def test_apreme_caption():
    from app.scrapers.platforms.apreme import parse_caption
    c = parse_caption("CASA T 12 - Casa em Nova Brasília, Ji-Paraná - para locação - Imobiliária Nova Opção")
    assert c == {"title": "CASA T 12", "type_name": "Casa", "neighborhood": "Nova Brasília",
                 "city": "Ji-Paraná", "business": "rent"}
    assert parse_caption("X - Lote/Terreno em Centro, Ji-Paraná - à venda - Imob")["business"] == "sale"


def test_apreme_detail():
    from app.scrapers.platforms.apreme import parse_detail
    html = """<html><body>
    <script type="application/ld+json">{"@type":"RealEstateListing","name":"Casa no Alto Alegre",
     "description":"Desc","offers":{"price":"1990.00"},"image":["https://img.apresenta.me/a.jpg"],
     "address":{"addressLocality":"Ji-Paraná","streetAddress":"Rua Bauru 3055"}}</script>
    <div>Características do Imóvel</div><div>Referência:</div><div>1631</div>
    <div>Quartos:</div><div>2 (sendo 1 suíte)</div><div>Banheiro:</div><div>1</div><div>Vagas:</div><div>2</div>
    <h2>Veja estes imóveis relacionados!</h2><div>Quartos: 9</div></body></html>"""
    d = parse_detail(html)
    assert d["price"] == "1990.00" and d["bedrooms"] == "2" and d["suites"] == "1"
    assert d["bathrooms"] == "1" and d["garage"] == "2" and d["city"] == "Ji-Paraná"


# ---------------------------------------------------------------- Loft ---
def test_loft_slug_and_title():
    from app.scrapers.platforms.loft import SLUG_RE, TITLE_RE
    m = SLUG_RE.match("casa-sao-pedro-ji-parana-ro-3-quartos-230m2-890")
    assert m.group("id") == "890" and m.group("q") == "3" and m.group("area") == "230"
    t = TITLE_RE.match("Terreno à venda no Parque Amazonas, Ji-Paraná").groupdict()
    assert t["type"] == "Terreno" and t["hood"] == "Parque Amazonas" and t["city"] == "Ji-Paraná"


def test_loft_detail_prices_from_rsc():
    from app.scrapers.platforms.loft import parse_detail
    html = ('<html><head><title>Casa para aluguel em São Pedro, Ji-Paraná</title></head><body>'
            '<span>3<!-- --> Banheiro<!-- -->s</span><span>2<!-- --> Vaga<!-- -->s</span>'
            '<span>336<!-- --> m²</span><p style="white-space:pre-line">Excelente casa</p>'
            '<script>self.__next_f.push([1,"{\\"status\\":\\"Venda e Aluguel\\",\\"valorVenda\\":\\"1200000\\",'
            '\\"valorLocacao\\":\\"7000\\",\\"valorIptu\\":\\"0\\"}"])</script></body></html>')
    d = parse_detail(html)
    assert d["sale_price"] == 1200000 and d["rent_price"] == 7000 and d["iptu"] is None
    assert d["bathrooms"] == "3" and d["garage"] == "2" and d["area"] == "336"
    cls = get_scraper("sadeq")
    out = cls(uuid.uuid4(), cls.default_url).normalize({**d, "id": "890", "url": "https://sadeqimoveis.com.br/imovel/x-890"})
    assert out["business_type"] == "sale" and out["price"] == 1200000.0
    assert out["neighborhood"] == "São Pedro" and out["city"] == "Ji-Paraná"


# ---------------------------------------------------------------- robots ---
def test_robots_most_specific_rule_wins():
    import asyncio
    import httpx
    from app.scrapers.fetcher import PoliteClient

    robots = "User-agent: *\nAllow: /\nDisallow: /busca\nCrawl-delay: 5\n"

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=robots, headers={"content-type": "text/plain"})
        return httpx.Response(200, text="ok")

    async def run():
        PoliteClient._robots_cache.clear()
        async with PoliteClient(min_delay=0, max_delay=0) as c:
            c._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            assert await c._allowed("https://t.example/imoveis")
            assert not await c._allowed("https://t.example/busca?x=1")
            assert PoliteClient._crawl_delay.get("t.example") == 5.0
        PoliteClient._robots_cache.clear()
        PoliteClient._crawl_delay.clear()

    asyncio.run(run())


def test_throttle_is_shared_between_clients():
    import asyncio
    import time
    from app.scrapers.fetcher import PoliteClient

    async def run():
        PoliteClient._last_hit.clear()
        a = PoliteClient(min_delay=0.3, max_delay=0.3)
        b = PoliteClient(min_delay=0.3, max_delay=0.3)
        t0 = time.monotonic()
        await a._throttle("h.example")
        await b._throttle("h.example")  # outra instância, mesmo host -> espera
        return time.monotonic() - t0

    assert asyncio.run(run()) >= 0.28

"""
Registro das imobiliárias atendidas por scrapers genéricos de plataforma.

Para adicionar uma imobiliária nova que use uma plataforma já suportada, basta
uma classe de 4 linhas aqui + a linha correspondente em `sources` (migração ou
`python -m app.cli sync-sources`).
"""
from app.scrapers.platforms.imobibrasil import ImobibrasilScraper
from app.scrapers.platforms.imobzi import ImobziScraper
from app.scrapers.platforms.union import UnionScraper
from app.scrapers.registry import register_scraper

# --------------------------- Imobzi --------------------------------------- #

@register_scraper("jardins")
class JardinsScraper(ImobziScraper):
    source_name = "Jardins Imobiliaria"
    domains = ("jardinsimobiliaria.com.br",)
    default_url = "https://www.jardinsimobiliaria.com.br"


@register_scraper("nogueira")
class NogueiraScraper(ImobziScraper):
    source_name = "Imobiliaria Nogueira"
    domains = ("imobiliarianogueira.com.br",)
    default_url = "https://www.imobiliarianogueira.com.br"


@register_scraper("valentim")
class ValentimScraper(ImobziScraper):
    source_name = "Valentim Imoveis"
    domains = ("valentimimoveis.com",)
    default_url = "https://www.valentimimoveis.com"


@register_scraper("dias")
class DiasScraper(ImobziScraper):
    source_name = "Dias Imoveis"
    domains = ("imoveisdias.com.br",)
    default_url = "https://www.imoveisdias.com.br"


# --------------------------- Imobibrasil ---------------------------------- #

@register_scraper("achou")
class AchouScraper(ImobibrasilScraper):
    source_name = "Achou Imoveis Ji-Parana"
    domains = ("achouimoveisjiparana.com.br",)
    default_url = "https://www.achouimoveisjiparana.com.br"


@register_scraper("calixto")
class CalixtoScraper(ImobibrasilScraper):
    source_name = "Imobiliaria Calixto"
    domains = ("imobiliariacalixto.com.br",)
    default_url = "https://www.imobiliariacalixto.com.br"


@register_scraper("g3")
class G3Scraper(ImobibrasilScraper):
    source_name = "G3 Imoveis"
    domains = ("g3imoveisltda.com.br",)
    default_url = "https://www.g3imoveisltda.com.br"


# --------------------------- Union (uso.com.br) --------------------------- #

@register_scraper("city")
class CityScraper(UnionScraper):
    source_name = "City Imoveis"
    domains = ("cityimoveis.imb.br",)
    default_url = "https://cityimoveis.imb.br"


@register_scraper("investt")
class InvesttScraper(UnionScraper):
    source_name = "Investt Imoveis"
    domains = ("investtimoveis.com",)
    default_url = "https://investtimoveis.com"


# --------------------------- Imonov / Si9 --------------------------------- #
from app.scrapers.platforms.imonov import ImonovScraper  # noqa: E402


@register_scraper("arrimo")
class ArrimoScraper(ImonovScraper):
    source_name = "Arrimo Imoveis"
    domains = ("arrimoimoveis.com.br",)
    default_url = "https://www.arrimoimoveis.com.br"
    listing_patterns = ("/filtro/list/{fin}/todos/todas/todos/0-100000000/todos/todos/{page}",)


@register_scraper("habitare")
class HabitareScraper(ImonovScraper):
    source_name = "Habitare Ji-Parana"
    domains = ("habitarejipa.com.br",)
    default_url = "https://www.habitarejipa.com.br"
    listing_patterns = ("/filtro/{fin}/todos/todas/todos/todos/todos/todos/1/{page}",)


# --------------------------- Apre.me / Loft ------------------------------- #
from app.scrapers.platforms.apreme import ApremeScraper  # noqa: E402
from app.scrapers.platforms.loft import LoftScraper  # noqa: E402


@register_scraper("nova_opcao")
class NovaOpcaoScraper(ApremeScraper):
    source_name = "Nova Opcao Imoveis"
    domains = ("imobiliarianovaopcao.com.br",)
    default_url = "https://imobiliarianovaopcao.com.br"


@register_scraper("sadeq")
class SadeqScraper(LoftScraper):
    source_name = "Sadeq Imoveis"
    domains = ("sadeqimoveis.com.br",)
    default_url = "https://sadeqimoveis.com.br"

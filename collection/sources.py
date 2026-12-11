import csv
from pathlib import Path

from django.utils.text import slugify

# Each file lists organisations that might post a call; a row with a website becomes a source.
ORGANISATION_FILES = {
    'co-': 'companies.csv',
    'pr-': 'producers.csv',
    've-': 'venues.csv',
    'sc-': 'schools.csv',
}

INSTITUTION_KEYWORDS = (
    # \b: 'formaç' alone matched 'Informações'; 'seleção', not 'seleç', which matched 'filmes
    # selecionados' once accents were ignored (T-019).
    r'audiç|casting|elenco|candidatura|open call|oficina|workshop|\bformaç|estágio|masterclass'
    # \b: 'atriz' alone matched 'Beatriz', a performer's page on Teatro do Frio's sitemap.
    r'|residência|bolsa|intérpret|\bator|\batriz|\bactor|\bactriz|procura|recrut|concurso|seleção|convocat'
    # \b: 'curso' alone also matched 'Recursos Humanos', linked from almost every institution's site.
    r'|inscriç|laboratório|\bcurso'
    # Wording of calls the list above missed (T-021). Bare 'chamada' matched "uma mulher chamada
    # Maria"; 'circulação', 'apoios' and 'prémio' were left out: touring dossiers, sponsor pages and
    # award winners' news.
    r'|chamada aberta|chamada para|figuraç|figurante|mentoria|performer|talento|programa de apoio'
    r'|apoio (à|ao|aos|às)\b|\bfundo (de|europeu|para)\b|internacionaliza|\btreino|oportunidade'
    r'|locuç|locutor|voz off|banco de voz|dobragem|\bvagas?\b|precisa-se|precisamos|\baulas?\b'
    r'|jovens criadores|artistas emergentes'
)
TV_NEWS_KEYWORDS = (
    r'casting|elenco|audiç|gravaç|gravar|nova novela|nova série|arranc|figura|procura|recrut'
    r'|atores|atrizes|nova ficção|nova produção|rodagem|filmagens'
)

SOURCES = [
    {
        'slug': 'coffeepaste', 'name': 'Coffeepaste', 'tier': 'B', 'method': 'html',
        'url': 'https://www.coffeepaste.com/en/classificados/',
        'adapter': 'coffeepaste',
        'config': {'list_url': 'https://www.coffeepaste.com/en/classificados/'},
    },
    {
        'slug': 'encast', 'name': 'enCAST.pro', 'tier': 'B', 'method': 'html',
        'url': 'https://www.encast.pro/castings/portugal',
        'adapter': 'html_list',
        'config': {
            'list_url': 'https://www.encast.pro/castings/portugal',
            'link_pattern': r'/casting-call/',
        },
    },
    {
        'slug': 'tnsj', 'name': 'Teatro Nacional São João', 'tier': 'A', 'method': 'html',
        'url': 'https://www.tnsj.pt/pt/noticias/',
        'adapter': 'html_list',
        'config': {
            'list_url': 'https://www.tnsj.pt/pt/noticias/',
            'link_pattern': r'/pt/noticias/\d+/',
            'keywords': INSTITUTION_KEYWORDS,
        },
    },
    {
        'slug': 'tndm', 'name': 'Teatro Nacional D. Maria II', 'tier': 'A', 'method': 'html',
        'url': 'https://www.tndm.pt/noticias',
        'adapter': 'html_list',
        'config': {
            'list_url': 'https://www.tndm.pt/noticias',
            'scope': '.field--field_noticias',
            'link_pattern': r'^/[a-z0-9-]+$',
            'keywords': INSTITUTION_KEYWORDS,
        },
    },
    {
        # No keywords: open calls hide behind titles like "Clube de teatro", and it posts a few a month.
        'slug': 'visoes-uteis', 'name': 'Visões Úteis (notícias)', 'tier': 'A', 'method': 'html',
        'url': 'https://visoesuteis.pt/pt/noticias',
        'adapter': 'html_list',
        'config': {
            'list_url': 'https://visoesuteis.pt/pt/noticias',
            'link_pattern': r'/pt/noticia/',
        },
    },
    {
        'slug': 'sao-luiz', 'name': 'Teatro São Luiz', 'tier': 'A', 'method': 'api',
        'url': 'https://www.teatrosaoluiz.pt/',
        'adapter': 'wordpress',
        'config': {
            'endpoint': 'https://www.teatrosaoluiz.pt/wp-json/wp/v2/espetaculo',
            'search_terms': ['audição', 'audições', 'open call', 'casting'],
        },
    },
    {
        # Its homepage is built in JavaScript, so site_watch sees no links; the posts API has the auditions.
        'slug': 'eptc', 'name': 'EPTC (notícias)', 'tier': 'A', 'method': 'api',
        'url': 'https://www.eptc.pt/',
        'adapter': 'wordpress',
        'config': {
            'endpoint': 'https://www.eptc.pt/wp-json/wp/v2/posts',
            'search_terms': ['audição', 'audições', 'curso', 'workshop', 'semana aberta'],
        },
    },
    {
        'slug': 'plural-casting', 'name': 'Plural Entertainment (casting)', 'tier': 'A',
        'method': 'html',
        'url': 'https://pluralentertainment.com/casting-figuracao/atores/',
        'adapter': 'page',
        'config': {'urls': ['https://pluralentertainment.com/casting-figuracao/atores/']},
    },
    {
        'slug': 'plural-news', 'name': 'Plural Entertainment (notícias)', 'tier': 'signal',
        'method': 'rss',
        'url': 'https://pluralentertainment.com/',
        'adapter': 'rss',
        'config': {'feed_url': 'https://pluralentertainment.com/feed/'},
    },
    {
        'slug': 'ica', 'name': 'ICA (filmes produzidos)', 'tier': 'signal', 'method': 'html',
        'url': 'https://ica-ip.pt/',
        # Lists films already delivered, so no casting follows; see T-008.
        'active': False,
        'adapter': 'ica',
        'config': {
            'url': 'https://ica-ip.pt/pt/tabelas/filmes-produzidos-{year}/',
            'keywords': r'ficção',
        },
    },
    {
        'slug': 'film-commission', 'name': 'Portugal Film Commission', 'tier': 'signal',
        'method': 'html',
        'url': 'https://portugalfilmcommission.com/noticias/',
        'adapter': 'html_list',
        'config': {
            'list_url': 'https://portugalfilmcommission.com/noticias/',
            'link_pattern': r'/noticias/[^/]+/$',
        },
    },
    {
        'slug': 'atelevisao', 'name': 'A Televisão', 'tier': 'signal', 'method': 'rss',
        'url': 'https://www.atelevisao.com/',
        'adapter': 'rss',
        'config': {'feed_url': 'https://www.atelevisao.com/feed/', 'keywords': TV_NEWS_KEYWORDS},
    },
    {
        'slug': 'zapping', 'name': 'Zapping-TV', 'tier': 'signal', 'method': 'rss',
        'url': 'https://www.zapping-tv.com/',
        'adapter': 'rss',
        'config': {'feed_url': 'https://www.zapping-tv.com/feed/', 'keywords': TV_NEWS_KEYWORDS},
    },
    {
        'slug': 'magg', 'name': 'MAGG', 'tier': 'signal', 'method': 'rss',
        'url': 'https://magg.sapo.pt/tag/casting',
        'adapter': 'rss',
        'config': {'feed_url': 'https://magg.sapo.pt/tag/casting/feed/'},
    },
    {
        'slug': 'dgartes', 'name': 'DGArtes (oportunidades)', 'tier': 'B', 'method': 'rss',
        'url': 'https://www.dgartes.gov.pt/pt/taxonomy/term/123',
        'adapter': 'rss',
        'config': {
            'feed_url': 'https://www.dgartes.gov.pt/pt/taxonomy/term/123/feed',
            'fetch_detail': True,
        },
    },
    {
        'slug': 'ec-culture', 'name': 'Comissão Europeia (Cultura e Criatividade)', 'tier': 'B', 'method': 'rss',
        'url': 'https://culture.ec.europa.eu/',
        'adapter': 'rss',
        'config': {
            'feed_url': 'https://culture.ec.europa.eu/rss.xml',
            'keywords': r'call|mobility|residenc|funding|grant|culture moves',
            'fetch_detail': True,
        },
    },
    {
        'slug': 'perform-europe', 'name': 'Perform Europe', 'tier': 'B', 'method': 'rss',
        'url': 'https://performeurope.eu/',
        'adapter': 'rss',
        'config': {'feed_url': 'https://performeurope.eu/feed/', 'keywords': r'call|apply|open', 'fetch_detail': True},
    },
    {
        'slug': 'on-the-move', 'name': 'On the Move', 'tier': 'B', 'method': 'html',
        'url': 'https://on-the-move.org/news',
        'adapter': 'html_list',
        # robots.txt forbids the discipline filter, so the call's slug does the filtering.
        'config': {
            'list_url': 'https://on-the-move.org/news',
            'link_pattern': r'^/news/[a-z0-9-]*(portugal|theatre|theater|performing|perform|actor|acting|drama|culture-moves)[a-z0-9-]*$',
        },
    },
    {
        'slug': 'gda', 'name': 'Fundação GDA', 'tier': 'A', 'method': 'rss',
        'url': 'https://www.fundacaogda.pt/',
        'adapter': 'rss',
        'config': {'feed_url': 'https://www.fundacaogda.pt/feed/', 'fetch_detail': True},
    },
    {
        'slug': 'act', 'name': 'ACT Escola de Actores', 'tier': 'A', 'method': 'rss',
        'url': 'https://act-escoladeactores.com/act/proximos-workshops/',
        'adapter': 'rss',
        'config': {'feed_url': 'https://act-escoladeactores.com/feed/', 'fetch_detail': True},
    },
    {
        # The Ministry of Culture's list of open calls; carries GEPAC's notices, whose own site
        # refuses automated clients (T-018). Music, books, photography and museums are left out.
        'slug': 'cultura-portugal', 'name': 'Cultura Portugal (apoios)', 'tier': 'B', 'method': 'html',
        'url': 'https://culturaportugal.gov.pt/pt/criar/apoios/',
        'adapter': 'html_list',
        'config': {
            'list_url': 'https://culturaportugal.gov.pt/pt/criar/apoios/',
            'link_pattern': r'/pt/criar/apoios/[a-z0-9-]+/[a-z0-9-]+/$',
            'keywords': r'\|\s*(Artes|Teatro|Cinema|Apoios|Outros)\b',
        },
    },
    {
        'slug': 'vocare', 'name': 'Conservatório Vocare', 'tier': 'A', 'method': 'html',
        'url': 'https://conservatoriovocare.pt/formacoes',
        'adapter': 'page',
        'config': {
            'urls': [
                'https://conservatoriovocare.pt/formacao-dobragem-animacao',
                'https://conservatoriovocare.pt/formacao-locucao-radio',
            ],
        },
    },
]



def load_organisations(prefix):
    with Path(__file__).with_name(ORGANISATION_FILES[prefix]).open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def company_sources(companies, prefix='co-'):
    return [
        {
            'slug': f"{prefix}{slugify(company['name'])}"[:50],
            'name': company['name'],
            'tier': 'A',
            'method': 'html',
            'url': company['website'],
            'adapter': 'site_watch',
            'config': {'url': company['website'], 'keywords': INSTITUTION_KEYWORDS},
        }
        for company in companies
        if company['website'] and company.get('collect') != 'no'
    ]


for prefix in ORGANISATION_FILES:
    SOURCES += company_sources(load_organisations(prefix), prefix)

BY_SLUG = {source['slug']: source for source in SOURCES}

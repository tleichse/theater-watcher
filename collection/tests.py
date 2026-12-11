import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, TestCase
from django.utils import timezone as dj_timezone

from catalog.models import Action, Organisation, Source
from digest.schedule import LISBON

from .adapters import coffeepaste, html_list, ica, rss, site_watch, wordpress
from .collect import collect_source, prune_raw_text, sync_sources
from .extraction import export_pending, import_drafts
from .http import Disallowed, Fetcher
from .models import RawListing
from . import report
from .report import latest_run, render
from .sources import ORGANISATION_FILES, SOURCES, company_sources, load_organisations


class FakeResponse:
    def __init__(self, status_code, text, headers=None, url=None):
        self.status_code = status_code
        self.url = url
        self.content = text.encode('utf-8')
        self.headers = headers or {'Content-Type': 'text/html; charset=utf-8'}
        self.encoding = 'utf-8' if 'charset' in self.headers.get('Content-Type', '') else 'ISO-8859-1'

    @property
    def text(self):
        return self.content.decode(self.encoding)

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f'HTTP {self.status_code}')


class FakeSession:
    def __init__(self, pages, redirects=None):
        self.pages = pages
        self.redirects = redirects or {}
        self.headers = {}
        self.requested = []

    def get(self, url, timeout=None):
        return self.request('GET', url, timeout=timeout)

    def request(self, method, url, timeout=None, params=None):
        self.requested.append(url)
        final = self.redirects.get(url, url)
        status, text, *headers = self.pages.get(final, (404, ''))
        return FakeResponse(status, text, *headers, url=final)


def fetcher_for(pages, redirects=None):
    return Fetcher(session=FakeSession(pages, redirects), sleep=lambda seconds: None)


RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>Feed</title>
<item><title>Audições para nova peça</title><link>https://a.pt/1</link>
<description>&lt;p&gt;Procuramos atores&lt;/p&gt;</description>
<pubDate>Wed, 30 Sep 2026 10:00:00 +0000</pubDate></item>
<item><title>Audiências do mês</title><link>https://a.pt/2</link><description>Números</description></item>
</channel></rss>"""


class KeywordTests(SimpleTestCase):
    def test_institution_keywords_catch_differently_worded_calls(self):
        from .adapters.base import matches
        from .sources import INSTITUTION_KEYWORDS, TV_NEWS_KEYWORDS

        for headline in [
            'Procuram-se intérpretes para nova criação',
            'Recrutamento de atores para a temporada 2027',
            'Concurso para jovens criadores',
            'Inscrições abertas para o laboratório de verão',
            'Cursos de iniciação teatral',
        ]:
            self.assertTrue(matches(INSTITUTION_KEYWORDS, headline), headline)
        self.assertFalse(matches(INSTITUTION_KEYWORDS, 'Edições do TNSJ regressam à Feira do Livro'))
        self.assertFalse(matches(INSTITUTION_KEYWORDS, 'Recursos Humanos'))
        self.assertFalse(matches(INSTITUTION_KEYWORDS, '9 beatriz pereira'))
        self.assertTrue(matches(INSTITUTION_KEYWORDS, 'Procura-se atriz'))
        # Addresses carry no accents (T-019).
        for slug in ['2026 curtas vila do conde abre inscricoes para a 35a edicao', 'audicoes de voz', 'formacao']:
            self.assertTrue(matches(INSTITUTION_KEYWORDS, slug), slug)
        for text in ['Informações', 'marcacoes informacoes', 'filmes selecionados 2026']:
            self.assertFalse(matches(INSTITUTION_KEYWORDS, text), text)
        # Approved calls the list missed before T-021, and the measured noise it must still skip.
        for headline in [
            'Chamada aberta Binário — nova criação performativa',
            'Performers para anfitrião de experiência imersiva',
            'Apoio à circulação internacional de artistas',
            'Programa de apoio a criacao artistica contemporanea',
            'Fundo de Apoio ao Cinema',
            'Fundo Europeu de Festivais para Artistas Emergentes',
            'BOUNCE#6 — mentoria europeia para artistas de circo',
            'Procuramos locutores para banco de vozes',
            'Figurantes para série da RTP',
        ]:
            self.assertTrue(matches(INSTITUTION_KEYWORDS, headline), headline)
        for text in [
            'Monólogo de uma mulher chamada Maria',
            'Espetáculos disponíveis para circulação',
            'Parcerias e Apoios',
            'Filha da Água vence prémio principal',
            'Teatro das Figuras',
            'O fundo do mar',
        ]:
            self.assertFalse(matches(INSTITUTION_KEYWORDS, text), text)
        self.assertTrue(matches(TV_NEWS_KEYWORDS, 'SIC prepara nova ficção e já começou a rodagem'))
        self.assertFalse(matches(TV_NEWS_KEYWORDS, 'Audiências: empate marca último dia do mês'))


class FetcherTests(SimpleTestCase):
    def test_sends_user_agent_and_respects_robots(self):
        fetcher = fetcher_for({
            'https://a.pt/robots.txt': (200, 'User-agent: *\nDisallow: /private/'),
            'https://a.pt/public': (200, 'ok'),
        })
        self.assertEqual(fetcher.get('https://a.pt/public'), 'ok')
        self.assertIn('theater-watcher', fetcher.session.headers['User-Agent'])
        with self.assertRaises(Disallowed):
            fetcher.get('https://a.pt/private/page')

    def test_missing_robots_allows_and_server_error_blocks(self):
        fetcher = fetcher_for({
            'https://a.pt/page': (200, 'ok'),
            'https://b.pt/robots.txt': (503, ''),
        })
        self.assertEqual(fetcher.get('https://a.pt/page'), 'ok')
        with self.assertRaises(Disallowed):
            fetcher.get('https://b.pt/page')

    def test_utf8_page_without_charset_header_is_not_garbled(self):
        fetcher = fetcher_for({'https://a.pt/cursos': (200, '<p>Formação de Atores</p>', {'Content-Type': 'text/html'})})
        self.assertEqual(fetcher.get('https://a.pt/cursos'), '<p>Formação de Atores</p>')

    def test_waits_for_crawl_delay(self):
        waits = []
        fetcher = Fetcher(
            session=FakeSession({
                'https://a.pt/robots.txt': (200, 'User-agent: *\nCrawl-delay: 10'),
                'https://a.pt/1': (200, 'one'),
                'https://a.pt/2': (200, 'two'),
            }),
            sleep=waits.append,
            clock=lambda: 0.0,
        )
        fetcher.get('https://a.pt/1')
        fetcher.get('https://a.pt/2')
        self.assertEqual(waits, [10, 10])


class AdapterTests(SimpleTestCase):
    def test_rss_filters_by_keyword_and_reads_dates(self):
        fetcher = fetcher_for({'https://a.pt/feed': (200, RSS)})
        listings = list(rss.collect(fetcher, {'feed_url': 'https://a.pt/feed', 'keywords': 'audiç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://a.pt/1'])
        self.assertEqual(listings[0].text, 'Procuramos atores')
        self.assertEqual(listings[0].published_at, datetime(2026, 9, 30, 10, tzinfo=timezone.utc))

    def test_rss_detail_fetch_skips_known_urls(self):
        fetcher = fetcher_for({
            'https://a.pt/feed': (200, RSS),
            'https://a.pt/2': (200, '<main><h1>Audiências</h1><p>Texto completo</p></main>'),
        })
        config = {'feed_url': 'https://a.pt/feed', 'fetch_detail': True}
        listings = list(rss.collect(fetcher, config, {'https://a.pt/1'}))
        self.assertEqual([(listing.url, listing.text) for listing in listings], [('https://a.pt/2', 'Audiências\nTexto completo')])

    def test_rss_detail_fetch_skips_a_post_that_fails(self):
        fetcher = fetcher_for({
            'https://a.pt/feed': (200, RSS),
            'https://a.pt/2': (200, '<main><h1>Audiências</h1></main>'),
        })
        config = {'feed_url': 'https://a.pt/feed', 'fetch_detail': True, 'skip_failed_detail': True}
        listings = list(rss.collect(fetcher, config, set()))
        self.assertEqual([listing.url for listing in listings], ['https://a.pt/2'])

    def test_html_list_scopes_filters_and_fetches_details(self):
        listing_page = """<nav><a href="/menu">Audições menu</a></nav>
        <div class="news"><a href="/noticia-1">Abrem audições</a><a href="/noticia-2">Prémio</a>
        <a href="/noticia-3">Workshop</a></div>"""
        fetcher = fetcher_for({
            'https://t.pt/noticias': (200, listing_page),
            'https://t.pt/noticia-1': (200, '<header>menu</header><main><h1>Abrem audições</h1><p>Até 10 out</p></main>'),
        })
        config = {
            'list_url': 'https://t.pt/noticias', 'scope': '.news', 'link_pattern': r'^/noticia-\d$',
            'keywords': 'audiç|workshop',
        }
        listings = list(html_list.collect(fetcher, config, {'https://t.pt/noticia-3'}))
        self.assertEqual(len(listings), 1)
        self.assertEqual(listings[0].url, 'https://t.pt/noticia-1')
        self.assertEqual(listings[0].text, 'Abrem audições\nAté 10 out')

    def test_coffeepaste_reads_bundle_and_removes_contacts(self):
        item = {
            '_slug': {'all': 'procura-se-voz'}, '_title': {'all': 'Voz &amp; locução'},
            'datetime_publication_date': '2026-09-30T11:57:36.869Z', 'ref_category': 'c1', 'ref_place': 'p1',
            'text_name': {'all': 'Valeria'}, 'text_sponsor': {'all': 'Quinza'},
            'text_email': {'all': 'secret@example.org'},
            'text_how_to_sign_up': {'all': 'Enviar para voz@example.org ou 912 345 678'},
            'text_description': {'all': 'Procuramos vozes.<br/>Pagamento por minuto.'},
        }
        bundle = 'window.BndLyrContent = ' + json.dumps({
            'r1': {'items': [item], 'related': {'c1': {'_title': {'all': 'Oportunidade'}}, 'p1': {'_title': {'all': 'Lisboa'}}}},
            'r2': {'items': [item], 'related': {}},
            'other': {'items': [{'_slug': {'all': 'page'}}]},
        }) + ';'
        bundle_url = 'https://cdn.bndlyr.com/x/_p/content.abc_0.js?v=1'
        fetcher = fetcher_for({
            'https://c.pt/classificados/': (200, f'<script src="{bundle_url}"></script>'),
            bundle_url: (200, bundle),
        })
        listings = list(coffeepaste.collect(fetcher, {'list_url': 'https://c.pt/classificados/'}, set()))
        self.assertEqual(len(listings), 1)
        listing = listings[0]
        self.assertEqual(listing.url, 'https://www.coffeepaste.com/en/classificado/procura-se-voz/')
        self.assertEqual(listing.title, 'Voz & locução')
        for expected in ['Categoria: Oportunidade', 'Local: Lisboa', 'Publicado por: Valeria', 'Entidade: Quinza', 'Pagamento por minuto.']:
            self.assertIn(expected, listing.text)
        for leaked in ['secret@example.org', 'voz@example.org', '912 345 678']:
            self.assertNotIn(leaked, listing.text)

    def coffeepaste_fetcher(self, *slugs):
        items = [
            {'_slug': {'all': slug}, '_title': {'all': slug}, 'datetime_publication_date': f'2026-12-0{day}T10:00:00Z'}
            for day, slug in enumerate(slugs, start=1)
        ]
        bundle_url = 'https://cdn.bndlyr.com/x/_p/content.abc_0.js?v=1'
        return fetcher_for({
            'https://c.pt/classificados/': (200, f'<script src="{bundle_url}"></script>'),
            bundle_url: (200, 'window.BndLyrContent = ' + json.dumps({'r1': {'items': items}}) + ';'),
        })

    def test_coffeepaste_flags_a_gap_after_yielding_when_no_listed_post_is_known(self):
        fetcher = self.coffeepaste_fetcher('novo-a', 'novo-b')
        collected = []
        with self.assertRaises(coffeepaste.PossibleGap) as raised:
            for listing in coffeepaste.collect(fetcher, {'list_url': 'https://c.pt/classificados/'}, {'https://www.coffeepaste.com/en/classificado/antigo/'}):
                collected.append(listing.url)
        self.assertEqual(len(collected), 2)
        self.assertEqual(
            str(raised.exception),
            'none of the 2 posts listed was seen before, posts older than 2026-12-01 may be missing (backfill: see GOTCHAS)',
        )

    def test_coffeepaste_no_gap_when_a_listed_post_is_known_or_nothing_is(self):
        known = {'https://www.coffeepaste.com/en/classificado/antigo/'}
        listings = list(coffeepaste.collect(self.coffeepaste_fetcher('novo', 'antigo'), {'list_url': 'https://c.pt/classificados/'}, known))
        self.assertEqual(len(listings), 2)
        self.assertEqual(len(list(coffeepaste.collect(self.coffeepaste_fetcher('novo'), {'list_url': 'https://c.pt/classificados/'}, set()))), 1)

    def test_ica_keeps_matching_rows_with_unique_urls(self):
        table = """<table><tr><th>ANO</th><th>TIPO</th><th>FILME</th><th>REALIZADOR</th><th>PRODUTOR</th></tr>
        <tr><td>2026</td><td>FICÇÃO</td><td>Aquí</td><td>Tiago Guedes</td><td>Leopardo Filmes</td></tr>
        <tr><td>2026</td><td>DOCUMENTÁRIO</td><td>Mar</td><td>X</td><td>Y</td></tr></table>"""
        year = dj_timezone.now().year
        fetcher = fetcher_for({f'https://ica.pt/{year}/': (200, table)})
        listings = list(ica.collect(fetcher, {'url': 'https://ica.pt/{year}/', 'keywords': 'ficção'}, set()))
        self.assertEqual([(listing.url, listing.title) for listing in listings], [(f'https://ica.pt/{year}/#aqui', 'Aquí')])
        self.assertIn('Leopardo Filmes', listings[0].text)

    def test_wordpress_deduplicates_across_search_terms(self):
        post = {'link': 'https://s.pt/open-call', 'date_gmt': '2026-07-14T10:00:00',
                'title': {'rendered': 'Open call'}, 'content': {'rendered': '<p>Audições</p>'}}

        class Session(FakeSession):
            def request(self, method, url, timeout=None, params=None):
                if url.endswith('robots.txt'):
                    return FakeResponse(404, '')
                return FakeResponse(200, json.dumps([post]))

        fetcher = Fetcher(session=Session({}), sleep=lambda seconds: None)
        config = {'endpoint': 'https://s.pt/wp-json/wp/v2/espetaculo', 'search_terms': ['audição', 'open call']}
        listings = list(wordpress.collect(fetcher, config, set()))
        self.assertEqual(len(listings), 1)
        self.assertEqual(listings[0].text, 'Audições')


class CollectTests(TestCase):
    def setUp(self):
        sync_sources()
        self.source = Source.objects.get(slug='act')

    def run_with(self, pages):
        return collect_source(self.source, fetcher_for(pages))

    def feed(self, body):
        return {
            'https://act-escoladeactores.com/feed/': (200, RSS.replace('https://a.pt/', 'https://act-escoladeactores.com/')),
            'https://act-escoladeactores.com/1': (200, f'<main>{body}</main>'),
            'https://act-escoladeactores.com/2': (200, '<main>Outro</main>'),
        }

    def test_sync_is_idempotent_and_applies_active_flag(self):
        self.assertEqual(sync_sources(), len(SOURCES))
        self.assertEqual(Source.objects.count(), len(SOURCES))
        self.assertFalse(Source.objects.get(slug='ica').active)

    def test_sync_deactivates_a_source_no_longer_listed(self):
        Source.objects.create(slug='pr-gone', name='Gone', url='https://gone.pt/', tier='A', method='html')
        sync_sources()
        self.assertFalse(Source.objects.get(slug='pr-gone').active)

    def test_new_then_unchanged(self):
        self.assertEqual(self.run_with(self.feed('Workshop')).new, 2)
        result = self.run_with(self.feed('Workshop'))
        self.assertEqual((result.new, result.updated, result.error), (0, 0, ''))
        self.assertEqual(RawListing.objects.count(), 2)

    def test_work_network_filter_is_told_apart_from_a_broken_site(self):
        class FilteredSession(FakeSession):
            def request(self, method, url, timeout=None, params=None):
                raise requests.exceptions.SSLError('certificate verify failed: self-signed certificate in certificate chain')

        blocked = collect_source(self.source, Fetcher(session=FilteredSession({}), sleep=lambda seconds: None))
        self.assertTrue(blocked.blocked)
        broken = self.run_with({'https://act-escoladeactores.com/robots.txt': (500, '')})
        self.assertTrue(broken.error)
        self.assertFalse(broken.blocked)

    def test_changed_page_is_queued_for_extraction_again(self):
        source = Source.objects.get(slug='vocare')
        pages = {url: (200, '<main>Nível I em setembro</main>') for url in [
            'https://conservatoriovocare.pt/formacao-dobragem-animacao',
            'https://conservatoriovocare.pt/formacao-locucao-radio',
        ]}
        collect_source(source, fetcher_for(pages))
        RawListing.objects.update(extracted_at=dj_timezone.now())
        pages['https://conservatoriovocare.pt/formacao-locucao-radio'] = (200, '<main>Nível I em outubro</main>')
        result = collect_source(source, fetcher_for(pages))
        self.assertEqual(result.updated, 1)
        self.assertEqual(RawListing.objects.filter(extracted_at__isnull=True).count(), 1)

    def test_failure_is_reported_and_keeps_earlier_listings(self):
        pages = self.feed('Workshop')
        del pages['https://act-escoladeactores.com/2']
        result = self.run_with(pages)
        self.assertEqual(result.new, 1)
        self.assertIn('404', result.error)

    def test_prune_clears_old_text_but_keeps_the_url(self):
        self.run_with(self.feed('Workshop'))
        RawListing.objects.filter(url__endswith='/1').update(fetched_at=dj_timezone.now() - timedelta(days=61))
        self.assertEqual(prune_raw_text(), 1)
        pruned = RawListing.objects.get(url__endswith='/1')
        self.assertEqual(pruned.raw_text, '')
        self.assertEqual(self.run_with(self.feed('Changed')).new, 0)


class ExtractionTests(TestCase):
    def setUp(self):
        sync_sources()
        self.listing = RawListing.objects.create(
            source=Source.objects.get(slug='encast'), url='https://www.encast.pro/casting-call/x',
            raw_title='Atores para curta', raw_text='Procuramos atores em Braga.',
            fetched_at=datetime(2026, 9, 30, 9, tzinfo=timezone.utc),
        )

    def draft(self, **fields):
        return {
            'kind': 'casting', 'pillar': 'cinema', 'title': 'Atores 25–40 anos — curta em Braga',
            'summary': 'Curta-metragem procura atores.', 'region': 'north',
            'organisation': 'Paloma Filmes', 'deadline_at': '2026-10-10', **fields,
        }

    def run_import(self, *entries):
        return import_drafts({'results': list(entries)})

    def test_export_lists_only_listings_waiting_for_extraction(self):
        RawListing.objects.create(source=self.listing.source, url='https://e.pt/done', extracted_at=dj_timezone.now(), raw_text='x')
        RawListing.objects.create(source=self.listing.source, url='https://e.pt/pruned', raw_text='')
        data = export_pending()
        self.assertEqual([listing['id'] for listing in data['listings']], [self.listing.pk])

    def test_creates_pending_action_with_lisbon_deadline(self):
        result = self.run_import({'listing_id': self.listing.pk, 'actions': [self.draft()]})
        self.assertEqual((result.created, result.errors), (1, []))
        action = Action.objects.get()
        self.assertEqual(action.status, 'pending_review')
        self.assertEqual(action.organisation.name, 'Paloma Filmes')
        self.assertEqual(action.source_url, self.listing.url)
        self.assertEqual(action.first_seen_at, self.listing.fetched_at)
        self.assertEqual(action.deadline_at, datetime(2026, 10, 10, 23, 59, tzinfo=LISBON))
        self.listing.refresh_from_db()
        self.assertIsNotNone(self.listing.extracted_at)

    def test_matches_existing_organisation_ignoring_case_and_accents(self):
        existing = Organisation.objects.create(name='Associação Fictícia de Ensaio')
        self.run_import({'listing_id': self.listing.pk, 'actions': [self.draft(organisation='associacao ficticia de ensaio')]})
        self.assertEqual(Action.objects.get().organisation, existing)

    def test_skip_marks_listing_and_records_reason(self):
        result = self.run_import({'listing_id': self.listing.pk, 'skip_reason': 'figuração'})
        self.assertEqual((result.skipped, Action.objects.count()), (1, 0))
        self.listing.refresh_from_db()
        self.assertIsNotNone(self.listing.extracted_at)
        self.assertEqual(self.listing.skip_reason, 'figuração')

    def test_invalid_entry_is_reported_and_listing_stays_pending(self):
        result = self.run_import(
            {'listing_id': self.listing.pk, 'actions': [self.draft(), self.draft(title='Outra', region='abroad')]}
        )
        self.assertEqual(len(result.errors), 1)
        self.assertIn('region', result.errors[0])
        self.assertEqual(Action.objects.count(), 0)
        self.listing.refresh_from_db()
        self.assertIsNone(self.listing.extracted_at)

    def test_entry_needs_actions_or_skip_reason(self):
        result = self.run_import({'listing_id': self.listing.pk, 'actions': []})
        self.assertIn('skip_reason', result.errors[0])

    def test_duplicates_refresh_the_existing_action(self):
        self.run_import({'listing_id': self.listing.pk, 'actions': [self.draft()]})
        original = Action.objects.get()
        other = RawListing.objects.create(source=Source.objects.get(slug='coffeepaste'), url='https://c.pt/1', raw_text='x')
        third = RawListing.objects.create(source=Source.objects.get(slug='coffeepaste'), url='https://c.pt/2', raw_text='x')
        result = self.run_import(
            {'listing_id': other.pk, 'actions': [{'duplicate_of': original.pk}]},
            {'listing_id': third.pk, 'actions': [self.draft(title='Atores 25-40 anos: curta em Braga!')]},
        )
        self.assertEqual((result.created, result.duplicates), (0, 2))
        self.assertEqual(Action.objects.count(), 1)

    def test_reimport_is_ignored(self):
        entry = {'listing_id': self.listing.pk, 'actions': [self.draft()]}
        self.run_import(entry)
        self.assertEqual(self.run_import(entry).already_imported, 1)
        self.assertEqual(Action.objects.count(), 1)


class CompanySourceTests(TestCase):
    def test_site_with_a_feed_is_read_through_the_feed(self):
        homepage = """<html><head>
        <link rel="alternate" type="application/rss+xml" href="/comments/feed/">
        <link rel="alternate" type="application/rss+xml" href="/feed/"></head><body></body></html>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/feed/': (200, RSS.replace('https://a.pt/', 'https://co.pt/')),
            'https://co.pt/1': (200, '<main><h1>Audições para nova peça</h1><p>Até 20 out</p></main>'),
        })
        config = {'url': 'https://co.pt/', 'keywords': 'audiç'}
        listings = list(site_watch.collect(fetcher, config, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/1'])
        self.assertIn('Até 20 out', listings[0].text)

    def test_site_with_an_empty_feed_still_reads_its_homepage(self):
        homepage = """<link rel="alternate" type="application/rss+xml" href="/feed/">
        <a href="/noticias/audicoes-2027">Audições 2027</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/feed/': (200, '<?xml version="1.0"?><rss version="2.0"><channel><title>Co</title></channel></rss>'),
            'https://co.pt/noticias/audicoes-2027': (200, '<main><h1>Audições 2027</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/noticias/audicoes-2027'])

    def test_site_matches_keywords_in_the_link_address(self):
        homepage = """<a href="/cursos/curso-de-interprete">Saber mais</a>
        <a href="/cursos/estatutos">Saber mais</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/cursos/curso-de-interprete': (200, '<main><h1>Curso de intérprete</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'curso'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/cursos/curso-de-interprete'])

    def test_site_reads_its_sections_for_calls(self):
        homepage = """<a href="/oportunidades">Oportunidades</a><a href="/noticias">Notícias</a>
        <a href="/sobre">Sobre</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/oportunidades': (200, '<main><h1>Oportunidades</h1><p>Elenco para 2027</p></main>'),
            'https://co.pt/noticias': (200, '<a href="/noticias/audicoes-2027">Audições 2027</a><a href="/noticias/estreia">Estreia</a>'),
            'https://co.pt/noticias/audicoes-2027': (200, '<main><h1>Audições 2027</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertEqual(
            [listing.url for listing in listings],
            ['https://co.pt/oportunidades', 'https://co.pt/noticias/audicoes-2027'],
        )

    def test_site_with_few_links_reads_its_sitemap(self):
        index = '<sitemapindex><sitemap><loc>https://co.pt/pages-sitemap.xml</loc></sitemap></sitemapindex>'
        pages = '''<urlset><url><loc>https://co.pt/</loc></url><url><loc>https://co.pt/forma%C3%A7%C3%A3o</loc></url>
        <url><loc>https://co.pt/workshop-de-voz</loc></url><url><loc>https://co.pt/equipa</loc></url>
        <url><loc>https://outro.pt/audicoes</loc></url><url><loc>https://co.pt/cartaz.pdf</loc></url></urlset>'''
        fetcher = fetcher_for({
            'https://co.pt/': (200, '<div id="app"></div>'),
            'https://co.pt/sitemap.xml': (200, index),
            'https://co.pt/pages-sitemap.xml': (200, pages),
            'https://co.pt/forma%C3%A7%C3%A3o': (200, '<main><h1>Formação</h1></main>'),
            'https://co.pt/workshop-de-voz': (200, '<main><h1>Workshop de voz</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'workshop|formaç'}, set()))
        self.assertEqual(
            [listing.url for listing in listings],
            ['https://co.pt/forma%C3%A7%C3%A3o', 'https://co.pt/workshop-de-voz'],
        )

    def test_site_with_enough_links_skips_its_sitemap(self):
        homepage = ''.join(f'<a href="/p{n}">Página {n}</a>' for n in range(site_watch.FEW_LINKS))
        fetcher = fetcher_for({'https://co.pt/': (200, homepage)})
        list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertNotIn('https://co.pt/sitemap.xml', fetcher.session.requested)

    def test_site_skips_a_malformed_link(self):
        homepage = """<a href="http://[acf field=link_bilheteira]">Bilhetes</a>
        <a href="/audicoes">Audições</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/audicoes': (200, '<main><h1>Audições</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/audicoes'])

    def test_site_skips_a_page_its_robots_refuses(self):
        homepage = """<a href="/concurso/regulamento">Regulamento do concurso</a>
        <a href="/audicoes">Audições</a>"""
        fetcher = fetcher_for({
            'https://co.pt/robots.txt': (200, 'User-agent: *\nDisallow: /concurso/'),
            'https://co.pt/': (200, homepage),
            'https://co.pt/audicoes': (200, '<main><h1>Audições</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç|concurso'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/audicoes'])

    def test_site_follows_a_homepage_that_only_redirects(self):
        fetcher = fetcher_for({
            'https://co.pt/': (200, "<script>window.location = '/2026/';</script>"),
            'https://co.pt/2026/': (200, '<a href="/2026/audicoes">Audições</a>'),
            'https://co.pt/2026/audicoes': (200, '<main><h1>Audições</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/2026/audicoes'])

    def test_site_moved_to_another_host_is_read_where_it_landed(self):
        fetcher = fetcher_for(
            {
                'https://2026.co.pt/': (200, '<a href="/oficinas">Oficinas</a><a href="https://co.pt/arquivo">Arquivo</a>'),
                'https://2026.co.pt/oficinas': (200, '<main><h1>Oficinas</h1><a href="/oficinas/marionetas">Oficina de marionetas</a></main>'),
                'https://2026.co.pt/oficinas/marionetas': (200, '<main><h1>Oficina de marionetas</h1></main>'),
            },
            redirects={'https://co.pt/': 'https://2026.co.pt/'},
        )
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'oficina'}, set()))
        self.assertEqual(
            [listing.url for listing in listings],
            ['https://2026.co.pt/oficinas', 'https://2026.co.pt/oficinas/marionetas'],
        )

    def test_site_without_a_feed_follows_matching_own_links(self):
        homepage = """<a href="/noticias/audicoes-2027">Audições 2027</a>
        <a href="/espetaculos/hamlet">Hamlet</a>
        <a href="https://facebook.com/co">Audições no Facebook</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/noticias/audicoes-2027': (200, '<main><h1>Audições 2027</h1><p>Elenco jovem</p></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/noticias/audicoes-2027'])

    def test_site_matches_any_anchor_text_of_a_link(self):
        homepage = """<a href="/noticia/inscricoes"><img src="card.jpg"></a>
        <a href="/noticia/inscricoes">Estão abertas as inscrições</a>
        <a href="/noticia/inscricoes">Ler mais</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/noticia/inscricoes': (200, '<main><p>Programa de associação</p></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'inscriç'}, set()))
        self.assertEqual([listing.title for listing in listings], ['Estão abertas as inscrições'])

    def test_site_with_a_dead_feed_falls_back_to_its_links(self):
        homepage = """<link rel="alternate" type="application/rss+xml" href="/feed/">
        <a href="/noticias/audicoes-2027">Audições 2027</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/feed/': (500, ''),
            'https://co.pt/noticias/audicoes-2027': (200, '<main><h1>Audições 2027</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/noticias/audicoes-2027'])

    def test_site_skips_an_own_link_that_fails(self):
        homepage = """<a href="/portal">Inscrições de sócios</a>
        <a href="/noticias/audicoes-2027">Audições 2027</a>"""
        fetcher = fetcher_for({
            'https://co.pt/': (200, homepage),
            'https://co.pt/portal': (401, ''),
            'https://co.pt/noticias/audicoes-2027': (200, '<main><h1>Audições 2027</h1></main>'),
        })
        listings = list(site_watch.collect(fetcher, {'url': 'https://co.pt/', 'keywords': 'audiç|inscriç'}, set()))
        self.assertEqual([listing.url for listing in listings], ['https://co.pt/noticias/audicoes-2027'])

    def test_companies_file_becomes_sources_with_unique_short_slugs(self):
        companies = load_organisations('co-')
        sources = company_sources(companies)
        self.assertEqual(len(sources), sum(1 for company in companies if company['website'] and company['collect'] != 'no'))
        slugs = [source['slug'] for source in sources]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertTrue(all(len(slug) <= 50 and slug.startswith('co-') for slug in slugs))
        all_slugs = [source['slug'] for source in SOURCES]
        self.assertEqual(len(all_slugs), len(set(all_slugs)))

    def test_producers_file_becomes_sources_with_their_own_prefix(self):
        producers = load_organisations('pr-')
        sources = company_sources(producers, prefix='pr-')
        self.assertEqual(len(sources), sum(1 for producer in producers if producer['website'] and producer['collect'] != 'no'))
        self.assertTrue(all(len(source['slug']) <= 50 and source['slug'].startswith('pr-') for source in sources))

    def test_row_marked_not_collected_keeps_its_website_but_gets_no_source(self):
        rows = [
            {'name': 'Cine-Teatro X', 'website': 'https://www.cm-x.pt/', 'collect': 'no'},
            {'name': 'Teatro Y', 'website': 'https://teatroy.pt/', 'collect': ''},
        ]
        self.assertEqual([source['slug'] for source in company_sources(rows, prefix='ve-')], ['ve-teatro-y'])

    def test_organisation_files_have_unique_names_and_known_kinds_and_regions(self):
        rows = [row for prefix in ORGANISATION_FILES for row in load_organisations(prefix)]
        names = [row['name'] for row in rows]
        self.assertEqual(len(names), len(set(names)))
        for row in rows:
            self.assertIn(row.get('kind') or 'company', Organisation.Kind.values, row['name'])
            self.assertIn(row['region'], Organisation.Region.values + [''], row['name'])

    def test_sync_validates_companies_active_in_the_last_two_years(self):
        Organisation.objects.create(name='Razões Pessoais')
        year = dj_timezone.now().year
        companies = [
            {'name': 'Razões Pessoais', 'region': 'centre', 'website': '', 'last_active': str(year - 2)},
            {'name': 'Cassefaz', 'region': 'centre', 'website': 'https://cassefaz.com/', 'last_active': str(year - 3)},
            {'name': 'Teatro do Elefante', 'region': 'centre', 'website': '', 'last_active': ''},
        ]
        venues = [{'name': 'Teatro Viriato', 'kind': 'venue', 'region': 'centre', 'website': '', 'last_active': str(year)}]
        lists = {'co-': companies, 've-': venues}
        with patch('collection.collect.load_organisations', side_effect=lambda prefix: lists.get(prefix, [])):
            sync_sources()
        self.assertTrue(Organisation.objects.get(name='Razões Pessoais').validated)
        self.assertFalse(Organisation.objects.get(name='Cassefaz').validated)
        self.assertFalse(Organisation.objects.get(name='Teatro do Elefante').validated)
        self.assertEqual(Organisation.objects.get(name='Cassefaz').kind, Organisation.Kind.COMPANY)
        viriato = Organisation.objects.get(name='Teatro Viriato')
        self.assertEqual((viriato.kind, viriato.region), ('venue', 'centre'))


class RunReportTests(TestCase):
    def run_for(self, results, filtered=False):
        started = dj_timezone.now() - timedelta(minutes=5)
        return {
            'started_at': started.isoformat(), 'finished_at': dj_timezone.now().isoformat(),
            'filtered': filtered, 'results': results,
        }

    def result(self, slug, **fields):
        return {'source': slug, 'new': 0, 'updated': 0, 'error': '', 'blocked': False, 'pages': 1, 'seconds': 1.0, **fields}

    def setUp(self):
        for slug in ('co-a', 'co-b', 'pr-c'):
            Source.objects.create(slug=slug, name=slug, url=f'https://{slug}.pt/', tier='A', method='html')

    def test_report_counts_visited_productive_and_silent_sources(self):
        RawListing.objects.create(source=Source.objects.get(slug='co-a'), url='https://co-a.pt/1', raw_text='Audições')
        report = render(self.run_for([
            self.result('co-a', new=1, pages=3),
            self.result('co-b'),
            self.result('pr-c', error='SSLError: self-signed certificate', blocked=True, pages=0),
        ]))
        self.assertIn('| Visited this run | 3 |', report)
        self.assertIn('| Pages fetched | 4 (2.0 per reached source) |', report)
        self.assertIn('| Sources with new or changed content | 1 |', report)
        self.assertIn('Reached, but never produced a listing (1)', report)
        self.assertIn('| Not extracted yet | 1 |', report)
        self.assertNotIn('Partial run', report)

    def test_report_counts_actions_from_older_listings_apart(self):
        source = Source.objects.get(slug='co-a')
        old = dj_timezone.now() - timedelta(days=3)
        def action(title, **fields):
            return Action.objects.create(
                kind='training', pillar='theatre', title=title, region='centre',
                source=source, source_url='https://co-a.pt/x', **fields
            )
        known = action('Já existia', first_seen_at=old, last_seen_at=dj_timezone.now())
        action('Do arquivo', first_seen_at=old)
        run = self.run_for([self.result('co-a')])
        run['last_action_id'] = known.pk
        RawListing.objects.create(source=source, url='https://co-a.pt/old', raw_text='x', fetched_at=old, extracted_at=dj_timezone.now())
        RawListing.objects.create(source=source, url='https://co-a.pt/new', raw_text='x', extracted_at=dj_timezone.now())
        report = render(run)
        self.assertIn('| Already-known actions seen again | 1 |', report)
        self.assertIn('| Older listings extracted since this run started | 1 |', report)
        self.assertIn('| New actions from those older listings | 1 |', report)

    def test_report_warns_when_only_some_sources_were_visited(self):
        report = render(self.run_for([self.result('co-a')], filtered=True))
        self.assertIn('**Partial run: 1 of 3 active sources were visited** (`--source` filter).', report)

    def save(self, directory, name, run):
        (Path(directory) / f'{name}-collect.json').write_text(json.dumps(run), encoding='utf-8')

    def test_latest_run_skips_partial_runs(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(report, 'REPORT_DIR', Path(directory)):
            self.save(directory, '2026-12-01-0900', self.run_for([self.result('co-a')]))
            self.save(directory, '2026-12-02-0900', self.run_for([self.result('co-a')], filtered=True))
            self.assertEqual(latest_run().name, '2026-12-01-0900-collect.json')

    def test_full_report_lists_failures_of_partial_runs_since_the_previous_full_run(self):
        now = dj_timezone.now()
        def run_at(days_ago, results, filtered):
            run = self.run_for(results, filtered)
            run['started_at'] = (now - timedelta(days=days_ago)).isoformat()
            return run
        with tempfile.TemporaryDirectory() as directory, patch.object(report, 'REPORT_DIR', Path(directory)):
            self.save(directory, 'a', run_at(9, [self.result('co-a', error='PossibleGap: before the last full run')], True))
            self.save(directory, 'b', run_at(8, [self.result('co-a')], False))
            self.save(directory, 'c', run_at(3, [self.result('co-a', error='PossibleGap: posts older than 2026-12-01 may be missing')], True))
            self.save(directory, 'd', run_at(2, [self.result('pr-c', error='SSLError: self-signed certificate', blocked=True)], True))
            full = render(self.run_for([self.result('co-a')]))
            partial = render(self.run_for([self.result('co-a')], filtered=True))
        self.assertIn('### Failed in partial runs since the last full collect', full)
        self.assertIn('| co-a | PossibleGap: posts older than 2026-12-01 may be missing |', full)
        self.assertNotIn('before the last full run', full)
        self.assertNotIn('pr-c', full.split('### Failed in partial runs')[1].split('<details>')[0])
        self.assertNotIn('Failed in partial runs', partial)

"""Live scholarly search with bounded requests, source provenance, and explicit partial failures."""
from __future__ import annotations
import hashlib
import json
import re
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import httpx
from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET
from pydantic import ValidationError
from . import __version__
from .science_models import ResearchAuthor, ScholarlyMeta, ResearchRecord

NAMES = {'openalex':'OpenAlex', 'pubmed':'PubMed', 'semantic_scholar':'Semantic Scholar', 'arxiv':'arXiv', 'crossref':'Crossref', 'europe_pmc':'Europe PMC'}
_LOCKS = {k: threading.Lock() for k in NAMES}
_LAST = {k: 0.0 for k in NAMES}
_INTERVAL = {'openalex':1.05, 'pubmed':.35, 'semantic_scholar':1.05, 'arxiv':3.05, 'crossref':1.05, 'europe_pmc':1.05}
_MAX_RECORDS = 1000
_MAX_ABSTRACT_TOKENS = 20000

def clipped(value, limit=2000):
    return str(value).strip()[:limit] if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ''

def mapping(value):
    return value if isinstance(value, dict) else {}

def sequence(value):
    return value if isinstance(value, list) else []

def notice(warnings, message):
    if warnings is not None and message not in warnings:
        warnings.append(message)

def parsed_rows(items, parser, warnings=None):
    """One malformed upstream record must not discard an otherwise useful page."""
    out = []
    if len(items) > _MAX_RECORDS:
        notice(warnings, 'The provider returned an oversized page; only the first 1,000 records were inspected.')
    skipped = 0
    for item in items[:_MAX_RECORDS]:
        try:
            row = parser(item)
            if row is not None and row.metadata.title.strip():
                out.append(row)
            else:
                skipped += 1
        except (ValidationError, TypeError, ValueError, AttributeError, KeyError, IndexError):
            skipped += 1
    if skipped:
        notice(warnings, f'Skipped {skipped} malformed or untitled provider record(s).')
    return out

def numeric_id(value, kind):
    """Accept known identifier forms, never arbitrary trailing URL components."""
    value = clipped(value, 500)
    if kind == 'openalex':
        match = re.fullmatch(r'(?:https?://(?:api\.)?openalex\.org/(?:works/)?)?(W\d{1,20})/?', value, re.I)
        return match[1].upper() if match else ''
    if kind == 'semantic_scholar':
        return value.lower() if re.fullmatch(r'[0-9a-f]{40}', value, re.I) else ''
    if kind == 'pmid':
        match = re.fullmatch(r'(?:https?://(?:pubmed\.ncbi\.nlm\.nih\.gov/|(?:www\.)?ncbi\.nlm\.nih\.gov/pubmed/))?(\d{1,20})/?', value, re.I)
        return match[1] if match else ''
    if kind == 'pmcid':
        if value.isdigit() and len(value) <= 20:
            return 'PMC' + value
        match = re.fullmatch(r'(?:https?://(?:(?:www\.)?ncbi\.nlm\.nih\.gov/pmc/articles/|pmc\.ncbi\.nlm\.nih\.gov/articles/))?(PMC\d{1,20})/?', value, re.I)
        return match[1].upper() if match else ''
    if kind == 'arxiv':
        return value if re.fullmatch(r'(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?', value) else ''
    return ''

def count_value(value):
    return value if type(value) is int and value >= 0 else None

def access_value(value):
    if isinstance(value, bool):
        return value
    if value in ('Y', 'y'):
        return True
    if value in ('N', 'n'):
        return False
    return None

def inverted_abstract(index, warnings=None):
    """Reconstruct valid indexes without allocating from untrusted positions."""
    if not index:
        return ''
    if not isinstance(index, dict) or len(index) > _MAX_ABSTRACT_TOKENS:
        notice(warnings, 'An invalid or oversized OpenAlex abstract was omitted; its bibliography was retained.')
        return ''
    positions = {}
    valid = True
    size = 0
    for word, offsets in index.items():
        if not isinstance(word, str) or not word or len(word) > 2000 or not isinstance(offsets, list) or len(offsets) > _MAX_ABSTRACT_TOKENS:
            valid = False
            break
        for offset in offsets:
            if type(offset) is not int or not 0 <= offset < _MAX_ABSTRACT_TOKENS or (offset in positions and positions[offset] != word):
                valid = False
                break
            if offset not in positions:
                size += len(word) + 1
                if size > 100001:
                    valid = False
                    break
            positions[offset] = word
        if not valid:
            break
    if not valid or (positions and (min(positions) != 0 or max(positions) != len(positions) - 1)):
        notice(warnings, 'An invalid or incomplete OpenAlex abstract was omitted; its bibliography was retained.')
        return ''
    result = ' '.join(positions[i] for i in range(len(positions)))
    if len(result) > 100000:
        notice(warnings, 'An oversized OpenAlex abstract was omitted; its bibliography was retained.')
        return ''
    return result

def plain_query(query):
    """Compile a keyword seed for providers without Boolean relevance syntax.

    Negated clauses are omitted rather than turned into positive requirements.
    The caller records that this is a relevance search, not Boolean equivalence.
    """
    tokens = re.findall(r'"[^\"]*"|\(|\)|\b(?:AND|OR|NOT)\b|[^\s()]+', query)
    keep = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token == 'NOT':
            i += 1
            if i < len(tokens) and tokens[i] == '(':
                depth = 1
                i += 1
                while i < len(tokens) and depth:
                    depth += (tokens[i] == '(') - (tokens[i] == ')')
                    i += 1
            else:
                i += 1
            continue
        if token not in {'AND', 'OR', '(', ')'}:
            token = re.sub(r'\[[^]]*\]', '', token)
            token = re.sub(r'^(?:all|ti|au|abs|cat|id):', '', token, flags=re.I)
            keep.append(token.strip('"'))
        i += 1
    return ' '.join(re.sub(r'[-‐‑‒–—]', ' ', ' '.join(keep)).split())[:4000]

def stamp():
    return datetime.now(timezone.utc).isoformat()

def text(node):
    return ''.join(node.itertext()).strip() if node is not None else ''

def doi(value):
    value = re.sub(r'^(?:https?://(?:dx\.)?doi.org/|doi:\s*)', '', str(value or '').strip(), flags=re.I)
    return value.lower().rstrip(' .') if re.match(r'^10\.\d{4,9}/\S+$', value) else ''

def parsed_author(name):
    name = clipped(name, 400)
    if ',' in name:
        family, given = name.split(',', 1)
        return ResearchAuthor(family=family.strip()[:200], given=given.strip()[:200])
    words = name.split()
    if len(words) < 2 or re.search(r'consortium|group|collaboration|committee|team', name, re.I):
        return ResearchAuthor(literal=name)
    return ResearchAuthor(family=words[-1][:200], given=' '.join(words[:-1])[:200])

def year_of(value):
    m = re.search(r'\b(1[4-9]\d{2}|20\d{2}|21\d{2})\b', str(value or ''))
    return int(m[1]) if m else None

def safe_url(value):
    value = clipped(value, 2001)
    if len(value) > 2000:
        return ''
    try:
        p = urlsplit(value)
        return value if p.scheme in {'https','http'} and p.hostname and not p.username and not p.password else ''
    except ValueError:
        return ''

def record(meta: ScholarlyMeta, abstract=''):
    identifiers={key:getattr(meta,key) for key in ('doi','pmid','pmcid','arxiv_id','openalex_id','semantic_scholar_id') if getattr(meta,key)}
    # Conflicting secondary IDs must not create distinct rows with the same ID.
    # Cross-provider matches are resolved by merge_records, which keeps the
    # existing canonical row ID and any source/screening associations.
    identity=json.dumps(identifiers or {'title':meta.title.casefold(),'year':meta.year,'authors':[a.model_dump() for a in meta.authors]},sort_keys=True,ensure_ascii=False)
    return ResearchRecord(id='paper_'+hashlib.sha256(identity.encode()).hexdigest()[:16], metadata=meta, abstract=abstract[:100000])

def parse_openalex(raw: dict, warnings=None):
    def parse(p):
        if not isinstance(p, dict):
            return None
        ident = numeric_id(p.get('id'), 'openalex')
        ids = mapping(p.get('ids'))
        primary = mapping(p.get('primary_location'))
        oa_location = mapping(p.get('best_oa_location'))
        oa = mapping(p.get('open_access'))
        biblio = mapping(p.get('biblio'))
        abstract = inverted_abstract(p.get('abstract_inverted_index'), warnings)
        authors = [parsed_author(mapping(mapping(a).get('author')).get('display_name', '')) for a in sequence(p.get('authorships'))[:3000]]
        if p.get('is_authors_truncated') is True:
            notice(warnings, 'OpenAlex returned a shortened author list for a result; verify its complete bibliography before publication.')
        first, last = clipped(biblio.get('first_page'), 70), clipped(biblio.get('last_page'), 70)
        pages = first + ('–' + last if last and last != first else '')
        d = doi(p.get('doi') or ids.get('doi'))
        fulltext_url = safe_url(oa_location.get('pdf_url')) if oa_location.get('is_oa') is True or oa.get('is_oa') is True else ''
        # An OA landing page is a useful link, but never a verified full paper.
        url = safe_url(primary.get('landing_page_url')) or ('https://doi.org/' + d if d else '') or ('https://openalex.org/' + ident if ident else '')
        typ = clipped(p.get('type'), 400)
        meta = ScholarlyMeta(title=clipped(p.get('title') or p.get('display_name')), authors=authors,
            year=year_of(p.get('publication_year')), journal=clipped(mapping(primary.get('source')).get('display_name'), 600),
            volume=clipped(biblio.get('volume'), 100), issue=clipped(biblio.get('issue'), 100), pages=pages,
            doi=d, pmid=numeric_id(ids.get('pmid'), 'pmid'), pmcid=numeric_id(ids.get('pmcid'), 'pmcid'),
            openalex_id=ident, url=url, fulltext_url=fulltext_url, publication_type=typ,
            open_access=access_value(oa.get('is_oa')), preprint=typ == 'preprint', retracted=p.get('is_retracted') is True,
            keywords=[clipped(mapping(k).get('display_name'), 200) for k in sequence(p.get('keywords'))[:100] if clipped(mapping(k).get('display_name'), 200)],
            citations=count_value(p.get('cited_by_count')), metadata_sources=['openalex'], retrieved_at=stamp(),
            content_scope='abstract' if abstract else 'metadata')
        return record(meta, abstract)
    return parsed_rows(sequence(mapping(raw).get('results')), parse, warnings)

def parse_pubmed(raw: bytes, warnings=None):
    root = ET.fromstring(raw)
    def parse(item):
        article = item.find('./MedlineCitation/Article')
        if article is None:
            return None
        pmid = numeric_id(text(item.find('./MedlineCitation/PMID')), 'pmid')
        ids = {n.attrib.get('IdType'):text(n) for n in item.findall('./PubmedData/ArticleIdList/ArticleId')}
        journal = article.find('Journal')
        date = text(article.find('ArticleDate/Year')) or text(article.find('Journal/JournalIssue/PubDate/Year')) or text(article.find('Journal/JournalIssue/PubDate/MedlineDate'))
        authors = []
        for a in article.findall('AuthorList/Author')[:3000]:
            if a.find('CollectiveName') is not None:
                authors.append(ResearchAuthor(literal=text(a.find('CollectiveName'))[:400]))
            else:
                authors.append(ResearchAuthor(family=text(a.find('LastName'))[:200], given=(text(a.find('ForeName')) or text(a.find('Initials')))[:200]))
        abstract = '\n'.join((n.attrib.get('Label','')+': ' if n.attrib.get('Label') else '')+text(n) for n in article.findall('Abstract/AbstractText'))
        types = '; '.join(text(n) for n in article.findall('PublicationTypeList/PublicationType'))
        meta = ScholarlyMeta(title=text(article.find('ArticleTitle'))[:2000], authors=authors, year=year_of(date),
            journal=text(journal.find('Title'))[:600] if journal is not None else '', volume=text(article.find('Journal/JournalIssue/Volume'))[:100],
            issue=text(article.find('Journal/JournalIssue/Issue'))[:100], pages=(text(article.find('Pagination/StartPage')) or text(article.find('Pagination/MedlinePgn')))[:150],
            doi=doi(ids.get('doi')), pmid=pmid, pmcid=numeric_id(ids.get('pmc'), 'pmcid'), url='https://pubmed.ncbi.nlm.nih.gov/'+pmid+'/' if pmid else '',
            publication_type=types[:400], preprint='preprint' in types.lower(), retracted='retracted publication' in types.lower(),
            keywords=[text(k)[:200] for k in item.findall('./MedlineCitation/KeywordList/Keyword')[:100] if text(k)],
            metadata_sources=['pubmed'], retrieved_at=stamp(), content_scope='abstract' if abstract else 'metadata')
        return record(meta, abstract)
    return parsed_rows(root.findall('.//PubmedArticle'), parse, warnings)

def parse_semantic(raw: dict, warnings=None):
    def parse(p):
        if not isinstance(p, dict):return None
        ext=mapping(p.get('externalIds'));journal=mapping(p.get('journal'));abstract=clipped(p.get('abstract'), 100000)
        types='; '.join(clipped(t, 100) for t in sequence(p.get('publicationTypes')))[:400]
        arxiv=numeric_id(ext.get('ArXiv'), 'arxiv');d=doi(ext.get('DOI'))
        pdf=safe_url(mapping(p.get('openAccessPdf')).get('url'))
        oa=access_value(p.get('isOpenAccess'))
        if pdf:oa=True
        meta=ScholarlyMeta(title=clipped(p.get('title')),authors=[parsed_author(mapping(a).get('name','')) for a in sequence(p.get('authors'))[:3000]],year=year_of(p.get('year')),
            journal=clipped(journal.get('name') or p.get('venue'), 600),volume=clipped(journal.get('volume'), 100),pages=clipped(journal.get('pages'), 150),
            doi=d,pmid=numeric_id(ext.get('PubMed'), 'pmid'),pmcid=numeric_id(ext.get('PubMedCentral'), 'pmcid'),arxiv_id=arxiv,
            semantic_scholar_id=numeric_id(p.get('paperId'), 'semantic_scholar'), open_access=oa, citations=count_value(p.get('citationCount')),
            url=safe_url(p.get('url')),fulltext_url=pdf,
            publication_type=types,preprint=('preprint' in types.lower() or bool(arxiv and not d and not journal)),
            metadata_sources=['semantic_scholar'],retrieved_at=stamp(),content_scope='abstract' if abstract else 'metadata')
        return record(meta,abstract)
    return parsed_rows(sequence(mapping(raw).get('data')), parse, warnings)

def parse_arxiv(raw:bytes, warnings=None):
    root=ET.fromstring(raw);ns={'a':'http://www.w3.org/2005/Atom','x':'http://arxiv.org/schemas/atom','o':'http://a9.com/-/spec/opensearch/1.1/'}
    total=int(text(root.find('o:totalResults',ns)) or 0)
    def parse(p):
        address=text(p.find('a:id',ns));title=' '.join(text(p.find('a:title',ns)).split())
        if not title or '/api/errors' in address:return None
        ident=numeric_id(address.split('/abs/')[-1], 'arxiv');abstract=' '.join(text(p.find('a:summary',ns)).split())
        pdf=next((l.attrib.get('href','') for l in p.findall('a:link',ns) if l.attrib.get('title')=='pdf'),'')
        meta=ScholarlyMeta(title=title[:2000],authors=[parsed_author(text(a.find('a:name',ns))) for a in p.findall('a:author',ns)[:3000]],
            year=year_of(text(p.find('a:published',ns))),doi=doi(text(p.find('x:doi',ns))),arxiv_id=ident,
            journal=text(p.find('x:journal_ref',ns))[:600],url='https://arxiv.org/abs/'+ident if ident else '',
            fulltext_url=safe_url(pdf).replace('http://','https://',1),publication_type='Preprint',preprint=True,open_access=True,
            metadata_sources=['arxiv'],retrieved_at=stamp(),content_scope='abstract' if abstract else 'metadata')
        return record(meta,abstract)
    return parsed_rows(root.findall('a:entry',ns), parse, warnings),total

def parse_crossref(raw:dict, warnings=None):
    def parse(p):
        if not isinstance(p, dict):return None
        titles=sequence(p.get('title'));title=clipped(titles[0]) if titles else ''
        if not title:return None
        dp=sequence(mapping(p.get('published') or p.get('published-print') or p.get('published-online')).get('date-parts'))
        first_date=sequence(dp[0]) if dp else []
        abstract=BeautifulSoup(clipped(p.get('abstract'), 200000), 'html.parser').get_text(' ',strip=True)
        journals=sequence(p.get('container-title'));journal=clipped(journals[0], 600) if journals else '';typ=clipped(p.get('type'), 400)
        # A retraction notice's update-to points at the original article; it
        # does not mean the notice itself is retracted. Crossref exposes the
        # reverse updated-by relation on the retracted article. An in-situ
        # retraction can point from a DOI to itself.
        own_doi=doi(p.get('DOI'))
        retracted=any(clipped(mapping(x).get('type')).lower()=='retraction' for x in sequence(p.get('updated-by')))
        retracted |= bool(own_doi) and any(
            clipped(mapping(x).get('type')).lower()=='retraction' and doi(mapping(x).get('DOI'))==own_doi
            for x in sequence(p.get('update-to')))
        meta=ScholarlyMeta(title=title,authors=[ResearchAuthor(family=clipped(mapping(a).get('family'), 200),given=clipped(mapping(a).get('given'), 200),literal=clipped(mapping(a).get('name'), 400)) for a in sequence(p.get('author'))[:3000]],
            year=year_of(first_date[0] if first_date else None),journal=journal,volume=clipped(p.get('volume'), 100),issue=clipped(p.get('issue'), 100),pages=clipped(p.get('page') or p.get('article-number'), 150),
            doi=doi(p.get('DOI')),url=safe_url(p.get('URL')),publication_type=typ,preprint=typ=='posted-content',retracted=retracted,
            citations=count_value(p.get('is-referenced-by-count')),
            metadata_sources=['crossref'],retrieved_at=stamp(),content_scope='abstract' if abstract else 'metadata')
        return record(meta,abstract)
    return parsed_rows(sequence(mapping(mapping(raw).get('message')).get('items')), parse, warnings)

def parse_europe(raw:dict, warnings=None):
    def parse(p):
        if not isinstance(p, dict):return None
        journal=mapping(p.get('journalInfo'));abstract=BeautifulSoup(clipped(p.get('abstractText'), 200000), 'html.parser').get_text(' ',strip=True)
        authors=[]
        for a in sequence(mapping(p.get('authorList')).get('author'))[:3000]:
            a=mapping(a)
            authors.append(ResearchAuthor(family=clipped(a.get('lastName'), 200),given=clipped(a.get('firstName'), 200),literal=clipped(a.get('collectiveName'), 400)))
        if not authors:authors=[parsed_author(a.strip()) for a in clipped(p.get('authorString'), 100000).split(',')[:3000] if a.strip()]
        pmid=numeric_id(p.get('pmid') or (p.get('id') if p.get('source') == 'MED' else ''), 'pmid')
        pmcid=numeric_id(p.get('pmcid'), 'pmcid')
        url='https://europepmc.org/article/'+clipped(p.get('source') or 'MED', 20)+'/'+clipped(p.get('id'), 100)
        meta=ScholarlyMeta(title=clipped(p.get('title')),authors=authors,year=year_of(p.get('pubYear')),journal=clipped(mapping(journal.get('journal')).get('title'), 600),
            volume=clipped(journal.get('volume'), 100),issue=clipped(journal.get('issue'), 100),pages=clipped(p.get('pageInfo'), 150),doi=doi(p.get('doi')),pmid=pmid,pmcid=pmcid,
            url=safe_url(url),open_access=access_value(p.get('isOpenAccess')),citations=count_value(p.get('citedByCount')),
            keywords=[clipped(k, 200) for k in sequence(mapping(p.get('keywordList')).get('keyword'))[:100] if clipped(k, 200)],
            publication_type='; '.join(clipped(t, 100) for t in sequence(mapping(p.get('pubTypeList')).get('pubType')))[:400],preprint=p.get('source')=='PPR',retracted=p.get('isRetracted')=='Y',
            metadata_sources=['europe_pmc'],retrieved_at=stamp(),content_scope='abstract' if abstract else 'metadata')
        return record(meta,abstract)
    return parsed_rows(sequence(mapping(mapping(raw).get('resultList')).get('result')), parse, warnings)

class ScholarlyClient:
    def __init__(self,vault=None,job=None,transport=None):
        self.vault,self.job,self.transport=vault,job,transport
        self._request_notes=[]
    def check(self):
        if self.job:self.job.check()
    def pause(self,seconds):
        if self.transport is not None:return
        if self.job:
            if self.job.cancel.wait(seconds):self.job.check()
        else:time.sleep(seconds)
    def get(self,db,url,params=None,headers=None):
        self.check()
        for attempt in range(2):
            with _LOCKS[db]:
                wait=max(0,_INTERVAL[db]-(time.monotonic()-_LAST[db]))
                self.pause(wait)
                _LAST[db]=time.monotonic()
                try:
                    with httpx.Client(timeout=30,follow_redirects=False,transport=self.transport) as c:
                        with c.stream('GET',url,params=params,headers={'User-Agent':f'GraphPaper/{__version__} scholarly research (https://github.com/AronAxe/GraphPaper)',**(headers or {})}) as res:
                            if res.status_code in {429,502,503,504} and attempt==0:
                                retry=res.headers.get('Retry-After','3')
                                try:
                                    delay=float(retry)
                                except ValueError:
                                    try:delay=(parsedate_to_datetime(retry)-datetime.now(timezone.utc)).total_seconds()
                                    except (ValueError,TypeError,OverflowError):delay=3
                                if not 0 <= delay <= 15:
                                    raise ValueError(f'{NAMES[db]} is temporarily rate-limited or unavailable (HTTP {res.status_code}). Retry later; other databases can still be searched.')
                                notice(self._request_notes, f'{NAMES[db]} required one retry after HTTP {res.status_code}.')
                                self.pause(max(2,delay))
                                continue
                            if res.status_code!=200:
                                advice='Try later or check its optional API key.' if res.status_code in {401,403,429} else 'This database did not complete.'
                                raise ValueError(f'{NAMES[db]} returned HTTP {res.status_code}. {advice}')
                            chunks=[];size=0
                            for chunk in res.iter_bytes():
                                size+=len(chunk);self.check()
                                if size>12_000_000:raise ValueError(f'{NAMES[db]} response exceeds 12 MB.')
                                chunks.append(chunk)
                            return b''.join(chunks)
                except httpx.TimeoutException:
                    raise ValueError(f'{NAMES[db]} timed out. Try again or search another database.') from None
                except httpx.HTTPError:
                    # Exception strings often include a complete request URL, including
                    # NCBI api_key. Never persist those strings in project search logs.
                    raise ValueError(f'{NAMES[db]} could not be reached. Check the connection or try later.') from None
        raise ValueError(f'{NAMES[db]} temporarily unavailable.')
    def key(self,name):
        return self.vault.get(name) if self.vault else ''
    def get_json(self,db,url,params=None,headers=None):
        try:
            data=json.loads(self.get(db,url,params,headers))
        except (json.JSONDecodeError,UnicodeDecodeError):
            raise ValueError(f'{NAMES[db]} returned an unreadable response.') from None
        if not isinstance(data,dict):
            raise ValueError(f'{NAMES[db]} returned an invalid response.')
        return data
    def search(self,db,query,plan):
        if db not in NAMES:raise ValueError('Unknown scholarly database')
        query=clipped(query,4000)
        if not query:raise ValueError('Enter a nonempty search query.')
        limit=plan.per_database;start=plan.year_from;end=plan.year_to
        actual=query;warnings=[];transformations=[];translated='';incomplete=False
        self._request_notes=[]
        mode=getattr(plan,'search_mode','keywords') if db=='openalex' else 'keywords'
        oa_only=getattr(plan,'open_access_only',False)
        if db=='openalex':
            if mode=='semantic':
                limit=min(limit,50)
                actual=query[:2000]
                params={'search.semantic':actual,'per_page':limit}
                if len(query)>2000:transformations.append('OpenAlex semantic search uses the first 2,000 characters.')
                if plan.per_database>50:transformations.append('OpenAlex semantic search returns at most 50 results per query.')
            else:
                search_key='search.exact' if re.search(r'\b\w{3,}\*|\w\?\w',actual) else 'search'
                params={search_key:actual,'per_page':limit}
                if search_key=='search.exact':transformations.append('Used exact, unstemmed search because the query contains wildcard terms.')
            filters=[]
            if start or end:filters.append(f'publication_year:{start or 1400}-{end or 2200}')
            if oa_only:filters.append('open_access.is_oa:true')
            if filters:params['filter']=','.join(filters)
            params['select']='id,title,doi,ids,publication_year,authorships,is_authors_truncated,primary_location,best_oa_location,open_access,biblio,abstract_inverted_index,type,is_retracted,keywords,cited_by_count'
            headers={'Authorization':'Bearer '+self.key('openalex')} if self.key('openalex') else {}
            data=self.get_json(db,'https://api.openalex.org/works',params,headers)
            if not isinstance(data.get('results'),list) or not isinstance(data.get('meta'),dict):raise ValueError('OpenAlex returned an invalid search response.')
            rows=parse_openalex(data,warnings);total=int(data['meta'].get('count',len(rows)))
            incomplete=data['meta'].get('timed_out') is True
            if incomplete:notice(warnings,'OpenAlex stopped this query early. Both the results and reported total are incomplete; narrow the query and search again.')
        elif db=='pubmed':
            if start or end:actual=f'({actual}) AND ("{start or 1400}"[Date - Publication] : "{end or 2200}"[Date - Publication])'
            if oa_only:actual=f'({actual}) AND free full text[sb]'
            extra={'api_key':self.key('ncbi')} if self.key('ncbi') else {}
            base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
            response=self.get_json(db,base+'esearch.fcgi',{'db':'pubmed','term':actual,'retmode':'json','retmax':limit,'sort':'relevance','tool':'GraphPaper',**extra})
            data=response.get('esearchresult')
            if not isinstance(data,dict) or not isinstance(data.get('idlist'),list):raise ValueError('PubMed returned an invalid search response.')
            if data.get('errorlist') or response.get('error'):raise ValueError('PubMed rejected part of the query. Check the terms and field syntax.')
            ids=[numeric_id(i,'pmid') for i in data['idlist'][:limit]]
            if any(not ident for ident in ids):notice(warnings,'PubMed returned an invalid identifier; that record was skipped.')
            ids=[ident for ident in ids if ident];total=int(data.get('count',0))
            translated=clipped(data.get('querytranslation'),12000)
            for value in mapping(data.get('warninglist')).values():
                for message in sequence(value) or [value]:
                    if clipped(message,500):notice(warnings,'PubMed: '+clipped(message,500))
            rows=parse_pubmed(self.get(db,base+'efetch.fcgi',{'db':'pubmed','id':','.join(ids),'retmode':'xml','tool':'GraphPaper',**extra}),warnings) if ids else []
            if oa_only:
                for row in rows:row.metadata.open_access=True
        elif db=='semantic_scholar':
            actual=plain_query(actual)
            if not actual:raise ValueError('Semantic Scholar needs at least one positive keyword.')
            if actual!=query:transformations.append('Converted to plain-text relevance keywords; Boolean syntax and NOT clauses were omitted. This is a relevance seed, not an equivalent Boolean search.')
            params={'query':actual,'limit':limit,'fields':'title,abstract,year,authors,externalIds,url,venue,journal,publicationTypes,openAccessPdf,isOpenAccess,citationCount'}
            if start or end:params['year']=f'{start or ""}-{end or ""}'
            if oa_only:params['openAccessPdf']=''
            headers={'x-api-key':self.key('semantic_scholar')} if self.key('semantic_scholar') else {}
            data=self.get_json(db,'https://api.semanticscholar.org/graph/v1/paper/search',params,headers)
            if not isinstance(data.get('data'),list):raise ValueError('Semantic Scholar returned an invalid search response.')
            rows,total=parse_semantic(data,warnings),int(data.get('total',0))
        elif db=='arxiv':
            if not re.search(r'\b(?:all|ti|au|abs|cat|id):',actual):
                actual=' AND '.join('all:'+w for w in re.findall(r'\w+',plain_query(actual))[:24])
                transformations.append('Converted the topic to arXiv all-field keyword terms (up to 24); use an arXiv-specific query to control Boolean matching.')
            if not actual:raise ValueError('arXiv needs at least one positive keyword.')
            if start or end:actual=f'({actual}) AND submittedDate:[{start or 1400}01010000 TO {end or 2200}12312359]'
            rows,total=parse_arxiv(self.get(db,'https://export.arxiv.org/api/query',{'search_query':actual,'start':0,'max_results':limit,'sortBy':'relevance','sortOrder':'descending'}),warnings)
        elif db=='crossref':
            actual=plain_query(actual)
            if not actual:raise ValueError('Crossref needs at least one positive keyword.')
            if actual!=query:transformations.append('Converted to plain-text relevance keywords; Boolean syntax and NOT clauses were omitted. Crossref does not execute this as an equivalent Boolean query.')
            params={'query':actual,'rows':limit};filters=[]
            if start:filters.append(f'from-pub-date:{start}-01-01')
            if end:filters.append(f'until-pub-date:{end}-12-31')
            if filters:params['filter']=','.join(filters)
            data=self.get_json(db,'https://api.crossref.org/works',params)
            if not isinstance(mapping(data.get('message')).get('items'),list):raise ValueError('Crossref returned an invalid search response.')
            rows,total=parse_crossref(data,warnings),int(data.get('message',{}).get('total-results',0))
            if oa_only:notice(warnings,'Crossref does not reliably establish open access. Records without confirmed open access were filtered out; OpenAlex, PubMed, Semantic Scholar, Europe PMC or arXiv can supply accessible papers.')
        elif db=='europe_pmc':
            if start or end:actual=f'({actual}) AND FIRST_PDATE:[{start or 1400}-01-01 TO {end or 2200}-12-31]'
            if oa_only:actual=f'({actual}) AND OPEN_ACCESS:Y'
            data=self.get_json(db,'https://www.ebi.ac.uk/europepmc/webservices/rest/search',{'query':actual,'format':'json','resultType':'core','pageSize':limit})
            if not isinstance(mapping(data.get('resultList')).get('result'),list):raise ValueError('Europe PMC returned an invalid search response.')
            rows,total=parse_europe(data,warnings),int(data.get('hitCount',0))
            if oa_only:
                for row in rows:
                    if row.metadata.open_access is None:row.metadata.open_access=True
        retrieved=len(rows);filtered=0
        if oa_only:
            rows=[row for row in rows if row.metadata.open_access is True]
            filtered=retrieved-len(rows)
        if actual!=query and not transformations:transformations.append('Added provider-specific date and/or open-access filters around the original query.')
        for message in self._request_notes:notice(warnings,message)
        return rows,{'database':db,'query':actual,'requested_query':query,'query_transformations':transformations,
            'translated_query':translated,'search_mode':mode,'requested_mode':getattr(plan,'search_mode','keywords'),
            'filters':{'year_from':start,'year_to':end,'open_access_only':oa_only},
            'total_hits':max(0,total),'retrieved':len(rows),'returned_before_access_filter':retrieved,'filtered_open_access':filtered,
            'limit':limit,'requested_limit':plan.per_database,'truncated':total>retrieved or incomplete or (mode=='semantic' and retrieved>=limit),
            'incomplete':incomplete,'warnings':warnings,'searched_at':stamp(),'status':'ok','error':''}
    def fulltext(self,record):
        meta=record.metadata
        if meta.pmcid:
            pmcid=meta.pmcid if meta.pmcid.startswith('PMC') else 'PMC'+meta.pmcid
            if not re.fullmatch(r'PMC\d+',pmcid):raise ValueError('Invalid PMC identifier')
            raw=self.get('europe_pmc',f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML')
            root=ET.fromstring(raw)
            body=root.find('body')
            if body is None:raise ValueError('No accessible full-text body was returned.')
            parts=[text(n) for n in body.iter() if n.tag in {'title','p'}]
            content='\n\n'.join(parts)
            if not content.strip():raise ValueError('The full-text response was empty.')
            return content[:2_000_000],f'https://europepmc.org/articles/{pmcid}',len(content)>2_000_000
        url=meta.fulltext_url
        if not url and meta.arxiv_id:url='https://arxiv.org/pdf/'+meta.arxiv_id
        if not url:raise ValueError('No open full-text link. Upload a licensed copy and attach it to this paper.')
        from .ingest import fetch_url
        title,content,url,warnings=fetch_url(url)
        if any('Web text only' in w for w in warnings):raise ValueError('The full-text link returned an HTML landing page, not a verified complete paper. Upload the full document instead.')
        if len(content)<300:raise ValueError('Full-text link returned too little readable content. Upload the paper instead.')
        return content,url,False

def keys_for(r):
    m=r.metadata;keys=[]
    if m.doi:keys.append('doi:'+m.doi.lower())
    if m.pmid:keys.append('pmid:'+m.pmid)
    if m.pmcid:keys.append('pmcid:'+m.pmcid)
    if m.arxiv_id:keys.append('arxiv:'+re.sub(r'v\d+$','',m.arxiv_id))
    if m.openalex_id:keys.append('openalex:'+m.openalex_id)
    if m.semantic_scholar_id:keys.append('semantic_scholar:'+m.semantic_scholar_id)
    title=re.sub(r'\W+','',m.title.casefold())
    if len(title)>30 and m.year:keys.append('title:'+title+':'+str(m.year))
    return keys or ['id:'+r.id]

def compatible_records(left, right, shared_key):
    """A matching title must not collapse distinct articles or paper versions."""
    a,b=left.metadata,right.metadata
    for field in ('doi','pmid','pmcid','arxiv_id','openalex_id','semantic_scholar_id'):
        av,bv=getattr(a,field),getattr(b,field)
        if field=='arxiv_id':av,bv=re.sub(r'v\d+$','',av),re.sub(r'v\d+$','',bv)
        if av and bv and av.casefold()!=bv.casefold():return False
    if shared_key.startswith(('title:','id:')):
        if a.year and b.year and a.year!=b.year:return False
        if a.authors and b.authors:
            an=re.sub(r'\W+','',(a.authors[0].family or a.authors[0].literal).casefold())
            bn=re.sub(r'\W+','',(b.authors[0].family or b.authors[0].literal).casefold())
            if an and bn and an!=bn:return False
    return True

def find_record(records, incoming):
    """Find the canonical merged row using the same identity guards as merging."""
    candidates=[(row,set(keys_for(row))) for row in records]
    for key in keys_for(incoming):
        for row,keys in candidates:
            if key in keys and compatible_records(row,incoming,key):return row
    return None

def merge_records(existing, incoming):
    result=[r.model_copy(deep=True) for r in existing];index={};duplicates=0
    def index_record(row):
        for key in keys_for(row):
            bucket=index.setdefault(key,[])
            if all(item is not row for item in bucket):bucket.append(row)
    for row in result:index_record(row)
    for value in incoming:
        new=value.model_copy(deep=True)
        prior=next((row for key in keys_for(new) for row in index.get(key,[]) if compatible_records(row,new,key)),None)
        if prior is None:
            if len(result)>=600:raise ValueError('Research library reached 600 unique records. Narrow the search.')
            result.append(new);prior=new
        else:
            duplicates+=1
            prior.metadata.metadata_sources=list(dict.fromkeys(prior.metadata.metadata_sources+new.metadata.metadata_sources))
            prior.searches=list(dict.fromkeys(prior.searches+new.searches))
            reviewed=bool(prior.source_id) or prior.decision!='unscreened'
            if len(new.abstract)>len(prior.abstract) and not reviewed:prior.abstract=new.abstract
            fields=['doi','pmid','pmcid','arxiv_id','openalex_id','semantic_scholar_id','fulltext_url']
            if not reviewed:fields+=['journal','volume','issue','pages','year']
            for k in fields:
                if not getattr(prior.metadata,k):setattr(prior.metadata,k,getattr(new.metadata,k))
            if not prior.metadata.authors and not reviewed:prior.metadata.authors=new.metadata.authors
            prior.metadata.keywords=list(dict.fromkeys(prior.metadata.keywords+new.metadata.keywords))[:100]
            if prior.metadata.open_access is None or new.metadata.open_access is True:
                prior.metadata.open_access=new.metadata.open_access
            if new.metadata.citations is not None:
                prior.metadata.citations=max(prior.metadata.citations or 0,new.metadata.citations)
            prior.metadata.retracted |= new.metadata.retracted
            if prior.abstract and prior.metadata.content_scope=='metadata':prior.metadata.content_scope='abstract'
        index_record(prior)
    return result,duplicates

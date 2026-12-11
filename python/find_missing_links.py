#!/usr/bin/env python3
# coding=utf-8
"""
Look up links that are missing in the BibTeX files and report them.

For each entry without an open access version (`pdf_url`/`arxiv_url`), a
publisher version (`doi_url`/`publisher_url`) or code (`code_url`), this script
queries public APIs and prints candidate BibTeX lines. It never modifies the
BibTeX files; verify the suggestions and copy them over manually.

Sources:
* arXiv API (title search): arXiv version, DOI, GitHub links mentioned in the
  abstract or the author comments.
* Semantic Scholar API (DOI lookup or title match): arXiv ID, DOI, open access PDF.
  Set the environment variable S2_API_KEY to use an API key (higher rate limit).

Responses are cached (see --cache), so repeated runs only query new entries.

Usage:
  python find_missing_links.py                     # all .bib files of this folder
  python find_missing_links.py pubs-reviewed.bib --min-year 2020
  python find_missing_links.py --key mirza22a --no-cache
"""
import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from pybtex.database.input import bibtex

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BIBS = ['pubs-reviewed.bib', 'pubs-other.bib', 'theses.bib']
USER_AGENT = 'bibtex-link-finder/1.0 (personal publication list maintenance)'
ARXIV_API = 'https://export.arxiv.org/api/query'
S2_API = 'https://api.semanticscholar.org/graph/v1/paper'
S2_FIELDS = 'title,year,externalIds,openAccessPdf'
ATOM = {'a': 'http://www.w3.org/2005/Atom', 'arxiv': 'http://arxiv.org/schemas/atom'}
# DOIs assigned by arXiv itself are not a publisher's version
ARXIV_DOI_PREFIX = '10.48550/'
ARXIV_STOPWORDS = {'with', 'from', 'that', 'this', 'into', 'over', 'than', 'their', 'when', 'what', 'which', 'your'}
GITHUB_RE =re.compile(r'https?://github\.com/[\w.-]+/[\w.-]+', re.IGNORECASE)

# Seconds to wait between requests to the same service (see their usage policies)
MIN_INTERVAL = {'arxiv': 3.0, 's2': 1.1}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('bibtex_files', nargs='*',
                        help=f'BibTeX files to check (default: {", ".join(DEFAULT_BIBS)}).')
    parser.add_argument('--key', action='append', default=[],
                        help='Only check the entry with this key (can be repeated).')
    parser.add_argument('--min-year', type=int, default=None,
                        help='Only check entries published in or after this year.')
    parser.add_argument('--min-similarity', type=float, default=0.9,
                        help='Minimum title similarity (0-1) to accept a title match (default: 0.9).')
    parser.add_argument('--no-arxiv', action='store_true', help='Skip the arXiv API.')
    parser.add_argument('--no-s2', action='store_true', help='Skip the Semantic Scholar API.')
    parser.add_argument('--cache', default=os.path.join(SCRIPT_DIR, '.link_cache.json'),
                        help='Path to the response cache (default: %(default)s).')
    parser.add_argument('--no-cache', action='store_true', help='Ignore and do not write the cache.')
    return parser.parse_args()


class Client:
    """Rate-limited, cached HTTP client for JSON/XML APIs."""

    def __init__(self, cache_file):
        self.cache_file = cache_file
        self.cache = {}
        if cache_file and os.path.exists(cache_file):
            with open(cache_file) as f:
                self.cache = json.load(f)
        self.last_request = {}

    def save(self):
        if self.cache_file:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=1, sort_keys=True)

    def get(self, service, url, headers=None):
        """Return the response body (str) or None if not found. Raises on other errors."""
        if url in self.cache:
            return self.cache[url]
        hdrs = {'User-Agent': USER_AGENT}
        hdrs.update(headers or {})
        for attempt in range(5):
            wait = MIN_INTERVAL[service] - (time.time() - self.last_request.get(service, 0))
            if wait > 0:
                time.sleep(wait)
            self.last_request[service] = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs), timeout=30) as resp:
                    body = resp.read().decode('utf-8')
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    body = None
                    break
                if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                    time.sleep(5 * 2 ** attempt)
                    continue
                raise
            except urllib.error.URLError:
                if attempt < 4:
                    time.sleep(5 * 2 ** attempt)
                    continue
                raise
        self.cache[url] = body
        return body


def plain_title(text):
    """Strip LaTeX markup from a BibTeX title."""
    text = re.sub(r'\\[a-zA-Z]+\s*', '', text)
    text = re.sub(r'[{}\\]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def normalize(text):
    return re.sub(r'[^a-z0-9]+', ' ', plain_title(text).lower()).strip()


def similarity(a, b):
    return difflib.SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def field(entry, key):
    """Return a non-empty field value or None. Disabled fields (`_key`) count as missing."""
    v = entry.fields.get(key, '').strip()
    return v or None


def doi_from_url(url):
    m = re.search(r'(10\.\d{4,9}/\S+)', url or '')
    return m.group(1).rstrip('.') if m else None


def missing_kinds(entry):
    kinds = []
    if not (field(entry, 'pdf_url') or field(entry, 'arxiv_url')):
        kinds.append('pdf')
    if not (field(entry, 'doi_url') or field(entry, 'publisher_url')):
        kinds.append('doi')
    if not field(entry, 'code_url'):
        kinds.append('code')
    return kinds


def query_arxiv(client, title, min_sim):
    """Return the best arXiv match {'arxiv_id','doi','github','similarity','title'} or None."""
    # arXiv's search drops stopwords, so an AND query containing one never matches:
    # only use longer, distinctive words
    words = [w for w in normalize(title).split() if len(w) > 3 and w not in ARXIV_STOPWORDS]
    if not words:
        return None
    query = ' AND '.join(f'ti:{w}' for w in words[:8])
    url = ARXIV_API + '?' + urllib.parse.urlencode({'search_query': query, 'max_results': 5})
    body = client.get('arxiv', url)
    if not body:
        return None
    best = None
    for e in ET.fromstring(body).findall('a:entry', ATOM):
        etitle = e.findtext('a:title', '', ATOM)
        sim = similarity(title, etitle)
        if sim < min_sim or (best and sim <= best['similarity']):
            continue
        abs_id = e.findtext('a:id', '', ATOM).rsplit('/abs/', 1)[-1]
        text = e.findtext('a:summary', '', ATOM) + ' ' + e.findtext('arxiv:comment', '', ATOM)
        best = {
            'arxiv_id': re.sub(r'v\d+$', '', abs_id),
            'doi': e.findtext('arxiv:doi', None, ATOM),
            'github': sorted({u.rstrip('.') for u in GITHUB_RE.findall(text)}),
            'similarity': sim,
            'title': ' '.join(etitle.split()),
        }
    return best


def query_s2(client, title, doi, min_sim):
    """Return a Semantic Scholar match {'arxiv_id','doi','oa_pdf','similarity','title'} or None."""
    headers = {'x-api-key': os.environ['S2_API_KEY']} if os.environ.get('S2_API_KEY') else None
    paper = None
    if doi and not doi.startswith(ARXIV_DOI_PREFIX):
        body = client.get('s2', f'{S2_API}/DOI:{urllib.parse.quote(doi)}?fields={S2_FIELDS}', headers)
        paper = json.loads(body) if body else None
    if paper is None:
        url = f'{S2_API}/search/match?' + urllib.parse.urlencode({'query': plain_title(title), 'fields': S2_FIELDS})
        body = client.get('s2', url, headers)
        data = (json.loads(body) or {}).get('data') if body else None
        paper = data[0] if data else None
    if not paper:
        return None
    sim = similarity(title, paper.get('title') or '')
    if sim < min_sim:
        return None
    ext = paper.get('externalIds') or {}
    oa = paper.get('openAccessPdf') or {}
    return {
        'arxiv_id': ext.get('ArXiv'),
        'doi': ext.get('DOI'),
        'oa_pdf': oa.get('url') or None,
        'similarity': sim,
        'title': paper.get('title'),
    }


def suggestions_for(entry, missing, arxiv, s2):
    """Return a list of (bib line, source) suggestions."""
    out = []
    if 'pdf' in missing:
        arxiv_ids = {r['arxiv_id']: src for r, src in ((arxiv, 'arXiv'), (s2, 'Semantic Scholar'))
                     if r and r.get('arxiv_id')}
        for aid, src in arxiv_ids.items():
            out.append((f'arxiv_url = {{https://arxiv.org/abs/{aid}}},', src))
        if not arxiv_ids and s2 and s2.get('oa_pdf'):
            out.append((f'pdf_url = {{{s2["oa_pdf"]}}},', 'Semantic Scholar (open access PDF)'))
    if 'doi' in missing:
        dois = {}
        for r, src in ((s2, 'Semantic Scholar'), (arxiv, 'arXiv')):
            d = r.get('doi') if r else None
            if d and not d.lower().startswith(ARXIV_DOI_PREFIX):
                dois.setdefault(d.lower(), (d, src))
        for d, src in dois.values():
            out.append((f'doi_url = {{https://doi.org/{d}}},', src))
    if 'code' in missing and arxiv:
        for gh in arxiv['github']:
            out.append((f'code_url = {{{gh}}},', 'arXiv abstract/comment'))
    return out


def main():
    args = parse_args()
    bib_files = args.bibtex_files or [os.path.join(SCRIPT_DIR, b) for b in DEFAULT_BIBS]
    client = Client(None if args.no_cache else args.cache)
    num_checked = num_found = 0
    try:
        for bib_file in bib_files:
            entries = bibtex.Parser().parse_file(bib_file).entries
            print(f'=== {os.path.basename(bib_file)} ({len(entries)} entries)')
            for key, entry in entries.items():
                if args.key and key not in args.key:
                    continue
                year = int(entry.fields.get('year', 0))
                if args.min_year and year < args.min_year:
                    continue
                missing = missing_kinds(entry)
                if not missing:
                    continue
                num_checked += 1
                title = entry.fields['title']
                doi = doi_from_url(field(entry, 'doi_url'))
                try:
                    arxiv = None if args.no_arxiv else query_arxiv(client, title, args.min_similarity)
                    s2 = None if args.no_s2 else query_s2(client, title, doi, args.min_similarity)
                except (urllib.error.URLError, OSError, ValueError, ET.ParseError) as e:
                    print(f'\n[{key}] lookup failed: {e}', file=sys.stderr)
                    continue
                suggestions = suggestions_for(entry, missing, arxiv, s2)
                if not suggestions:
                    continue
                num_found += 1
                print(f'\n[{key}] {year}: {plain_title(title)}')
                print(f'  missing: {", ".join(missing)}')
                for r, src in ((arxiv, 'arXiv'), (s2, 'Semantic Scholar')):
                    if r and r['similarity'] < 0.999:
                        print(f'  note: {src} title match {r["similarity"]:.2f}: "{r["title"]}"')
                for line, src in suggestions:
                    print(f'    {line:<70} % {src}')
    except KeyboardInterrupt:
        print('\nInterrupted.', file=sys.stderr)
    finally:
        client.save()
    print(f'\nChecked {num_checked} entries with missing links, found suggestions for {num_found}.')


if __name__ == '__main__':
    main()

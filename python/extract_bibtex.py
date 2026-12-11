#!/usr/bin/python
# coding=utf-8
"""
Parse my bibtex file and create jekyll-friendly collection entries.
"""
import argparse
import os
import sys
from functools import cmp_to_key
from pybtex.database.input import bibtex

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('bibtex_file', action='store', type=str,
        help='Path to input bibtex file.')
    parser.add_argument('output_folder', action='store', type=str,
        help='Output folder')
    return parser.parse_args()


def bib_escape(text):
    """Replace special characters to render bibentries in HTML."""
    escape_entities = [
        ('"', '&quot;'),
        ('\\& ', '&#92;&amp; '),
        ('\\', '&#92;'),
        ('{', '&#123;'),
        ('}', '&#125;'),
        ('~', '&#126;')
    ]
    for search, repl in escape_entities:
        text = text.replace(search, repl)
    return text


# Check latex special characters: https://en.wikibooks.org/wiki/LaTeX/Special_Characters#Escaped_codes
# HTML entitites: https://dev.w3.org/html5/html-author/charref
html_escape_entities_special = [
    # Quotation marks and apostrophes
    ("'", "&apos;"), ('"', '&quot;'),
    # Strip parentheses and unused commands
    ('\\emph', ''), ('\\textbf', ''),
    ('et al.', '<i>et al.</i>'),
    ('{', ''), ('}', ''),
    ('---', '&mdash;'),
    ('--', '&ndash;'),
    ('\\& ', '&amp; ')
]
html_escape_entities_i8n = [
    # Tilde
    ('\\~{a}', '&atilde;'), ('{\\~a}', '&atilde;'),
    ('\\~{A}', '&Atilde;'), ('{\\~A}', '&Atilde;'),
    ('\\~{n}', '&ntilde;'), ('{\\~n}', '&ntilde;'),
    ('\\~{N}', '&Ntilde;'), ('{\\~N}', '&Ntilde;'),
    ('\\~{o}', '&otilde;'), ('{\\~o}', '&otilde;'),
    ('\\~{O}', '&Otilde;'), ('{\\~O}', '&Otilde;'),
    ('\\~{i}', '&itilde;'), ('{\\~i}', '&itilde;'),
    ('\\~{I}', '&Itilde;'), ('{\\~I}', '&Itilde;'),
    ('\\~{u}', '&utilde;'), ('{\\~u}', '&utilde;'),
    ('\\~{U}', '&Utilde;'), ('{\\~U}', '&Utilde;'),
    # Carons
    ('\\v{c}', '&ccaron;'), ('{\\v c}', '&ccaron;'),
    ('\\v{C}', '&Ccaron;'), ('{\\v C}', '&Ccaron;'),
    ('\\v{d}', '&dcaron;'), ('{\\v d}', '&dcaron;'),
    ('\\v{D}', '&Dcaron;'), ('{\\v D}', '&Dcaron;'),
    ('\\v{e}', '&ecaron;'), ('{\\v e}', '&ecaron;'),
    ('\\v{E}', '&Ecaron;'), ('{\\v E}', '&Ecaron;'),
    ('\\v{l}', '&lcaron;'), ('{\\v l}', '&lcaron;'),
    ('\\v{L}', '&Lcaron;'), ('{\\v L}', '&Lcaron;'),
    ('\\v{n}', '&ncaron;'), ('{\\v n}', '&ncaron;'),
    ('\\v{N}', '&Ncaron;'), ('{\\v N}', '&Ncaron;'),
    ('\\v{r}', '&rcaron;'), ('{\\v r}', '&rcaron;'),
    ('\\v{R}', '&Rcaron;'), ('{\\v R}', '&Rcaron;'),
    ('\\v{s}', '&scaron;'), ('{\\v s}', '&scaron;'),
    ('\\v{S}', '&Scaron;'), ('{\\v S}', '&Scaron;'),
    ('\\v{t}', '&tcaron;'), ('{\\v t}', '&tcaron;'),
    ('\\v{T}', '&Tcaron;'), ('{\\v T}', '&Tcaron;'),
    ('\\v{z}', '&zcaron;'), ('{\\v z}', '&zcaron;'),
    ('\\v{Z}', '&Zcaron;'), ('{\\v Z}', '&Zcaron;'),
    # Acute accents
    ("\\'{a}", '&aacute;'), ("{\\' a}", '&aacute;'), ("{\\'a}", '&aacute;'),
    ("\\'{A}", '&Aacute;'), ("{\\' A}", '&Aacute;'), ("{\\'A}", '&Aacute;'),
    ("\\'{e}", '&eacute;'), ("{\\' e}", '&eacute;'), ("{\\'e}", '&eacute;'),
    ("\\'{E}", '&Eacute;'), ("{\\' E}", '&Eacute;'), ("{\\'E}", '&Eacute;'),
    ("\\'{i}", '&iacute;'), ("{\\' i}", '&iacute;'), ("{\\'i}", '&iacute;'),
    ("\\'{I}", '&Iacute;'), ("{\\' I}", '&Iacute;'), ("{\\'I}", '&Iacute;'),
    ("\\'{o}", '&oacute;'), ("{\\' o}", '&oacute;'), ("{\\'o}", '&oacute;'),
    ("\\'{O}", '&Oacute;'), ("{\\' O}", '&Oacute;'), ("{\\'O}", '&Oacute;'),
    ("\\'{u}", '&uacute;'), ("{\\' u}", '&uacute;'), ("{\\'u}", '&uacute;'),
    ("\\'{U}", '&Uacute;'), ("{\\' U}", '&Uacute;'), ("{\\'U}", '&Uacute;'),
    ("\\'{c}", '&cacute;'), ("{\\' c}", '&cacute;'), ("{\\'c}", '&cacute;'),
    ("\\'{C}", '&Cacute;'), ("{\\' C}", '&Cacute;'), ("{\\'C}", '&Cacute;'),
    ("\\'{l}", '&lacute;'), ("{\\' l}", '&lacute;'), ("{\\'l}", '&lacute;'),
    ("\\'{L}", '&Lacute;'), ("{\\' L}", '&Lacute;'), ("{\\'L}", '&Lacute;'),
    ("\\'{n}", '&nacute;'), ("{\\' n}", '&nacute;'), ("{\\'n}", '&nacute;'),
    # N("\\'{a}", '&aacute;'), ("{\\' a}", '&aacute;'), ("{\\'a}", '&aacute;'),
    # ("\\'{A}", '&Aacute;'), ("{\\' A}", '&Aacute;'), ("{\\'A}", '&Aacute;'),
    # R("\\'{a}", '&aacute;'), ("{\\' a}", '&aacute;'), ("{\\'a}", '&aacute;'),
    # ("\\'{A}", '&Aacute;'), ("{\\' A}", '&Aacute;'), ("{\\'A}", '&Aacute;'),
    # S("\\'{a}", '&aacute;'), ("{\\' a}", '&aacute;'), ("{\\'a}", '&aacute;'),
    # ("\\'{A}", '&Aacute;'), ("{\\' A}", '&Aacute;'), ("{\\'A}", '&Aacute;'),
    # Cedilla
    ('\\c{c}', '&ccedil;'), ('\\c{C}', '&Ccedil;'),
    ('\\c{g}', '&gcedil;'), ('\\c{G}', '&Gcedil;'),
    ('\\c{k}', '&kcedil;'), ('\\c{K}', '&Kcedil;'),
    ('\\c{l}', '&lcedil;'), ('\\c{L}', '&Lcedil;'),
    ('\\c{n}', '&ncedil;'), ('\\c{N}', '&Ncedil;'),
    ('\\c{r}', '&rcedil;'), ('\\c{R}', '&Rcedil;'),
    ('\\c{s}', '&scedil;'), ('\\c{S}', '&Scedil;'),
    ('\\c{t}', '&tcedil;'), ('\\c{T}', '&Tcedil;'),
    # Breve
    ('\\u{a}', '&abreve;'), ('\\u{A}', '&Abreve;'),
    ('\\u{g}', '&gbreve;'), ('\\u{G}', '&Gbreve;'),
    ('\\u{u}', '&ubreve;'), ('\\u{U}', '&Ubreve;'),
    # Grave accents
    ('\\`{a}', '&agrave;'), ('{\\` a}', '&agrave;'), ('{\\`a}', '&agrave;'),
    ('\\`{A}', '&Agrave;'), ('{\\` A}', '&Agrave;'), ('{\\`A}', '&Agrave;'),
    ('\\`{e}', '&egrave;'), ('{\\` e}', '&egrave;'), ('{\\`e}', '&egrave;'),
    ('\\`{E}', '&Egrave;'), ('{\\` E}', '&Egrave;'), ('{\\`E}', '&Egrave;'),
    ('\\`{i}', '&igrave;'), ('{\\` i}', '&igrave;'), ('{\\`i}', '&igrave;'),
    ('\\`{I}', '&Igrave;'), ('{\\` I}', '&Igrave;'), ('{\\`I}', '&Igrave;'),
    ('\\`{o}', '&ograve;'), ('{\\` o}', '&ograve;'), ('{\\`o}', '&ograve;'),
    ('\\`{O}', '&Ograve;'), ('{\\` O}', '&Ograve;'), ('{\\`O}', '&Ograve;'),
    ('\\`{u}', '&ugrave;'), ('{\\` u}', '&ugrave;'), ('{\\`u}', '&ugrave;'),
    ('\\`{U}', '&Ugrave;'), ('{\\` U}', '&Ugrave;'), ('{\\`U}', '&Ugrave;'),
    # German umlauts
    ('\\"{a}', '&auml;'), ('{\\" a}', '&auml;'), ('{\\"a}', '&auml;'), ('ä', '&auml;'),
    ('\\"{A}', '&Auml;'), ('{\\" A}', '&Auml;'), ('{\\"A}', '&Auml;'), ('Ä', '&Auml;'),
    ('\\"{o}', '&ouml;'), ('{\\" o}', '&ouml;'), ('{\\"o}', '&ouml;'), ('ö', '&ouml;'),
    ('\\"{O}', '&Ouml;'), ('{\\" O}', '&Ouml;'), ('{\\"O}', '&Ouml;'), ('Ö', '&Ouml;'),
    ('\\"{u}', '&uuml;'), ('{\\" u}', '&uuml;'), ('{\\"u}', '&uuml;'), ('ü', '&uuml;'),
    ('\\"{U}', '&Uuml;'), ('{\\" U}', '&Uuml;'), ('{\\"U}', '&Uuml;'), ('Ü', '&Uuml;'),
    ('ß', '&szlig;'), ('{\\ss}', '&szlig;'),
]

def html_escape(text, escape_special: bool = True):
    """Replace latex special characters with html entities."""
    if escape_special:  # Special treatment for ampersand
        text = text.replace('&', '&amp;')
    for search, repl in html_escape_entities_i8n:
        text = text.replace(search, repl)
    if escape_special:
      for search, repl in html_escape_entities_special:
          text = text.replace(search, repl)
    return text


def author_name(p, abbreviate):
    """Output the pybtex.Person's name"""
    def abbrev(name):
        if abbreviate:
            # Check if name starts with special character
            for search, _ in html_escape_entities_i8n:
                if name.startswith(search):
                    return search + '.'
            return name[:1] + '.'
        else:
            return name
    if abbreviate:    
        tokens = [abbrev(n) for n in p.first_names] + [abbrev(n) for n in p.middle_names] + p.prelast_names + p.last_names
        return ' '.join(tokens)
    else:
        # Invoked for the bibtex string
        last = ' '.join(p.prelast_names + p.last_names)
        first = ' '.join([abbrev(n) for n in p.first_names] + [abbrev(n) for n in p.middle_names])
        return last + ', ' + first


def extract_authors(persons, max_num, delimiter=', ', others='et al.', abbreviate=True):
    """Return a string representation of the author list."""
    names = [author_name(p, abbreviate) for p in persons]
    if max_num is None or len(names) <= max_num:
        return delimiter.join(names)
    else:
        return delimiter.join(names[:max_num] + [others])
    

def yaml_escape(text):
    """Escape a string for use within a double-quoted YAML scalar."""
    return text.replace('\\', '\\\\').replace('"', '\\"')


def first_field(entry, keys):
    """Return (key, value) of the first non-empty field in keys, or (None, None)."""
    for k in keys:
        v = entry.fields.get(k, '').strip()
        if v:
            return k, v
    return None, None


def collect_links(entry):
    """Return the list of (label, url, icon) links to display for a publication.

    The order of this list defines the display order on the website.
    """
    links = []
    # Open access/author's version (preferred) or arXiv
    key, url = first_field(entry, ['pdf_url', 'arxiv_url'])
    if url:
        links.append(('arXiv' if key == 'arxiv_url' else 'PDF', url, 'fas fa-file-pdf'))
    # Publisher's version
    key, url = first_field(entry, ['publisher_url', 'doi_url'])
    if url:
        links.append(('DOI' if key == 'doi_url' else 'Publisher', url, 'fas fa-book-open'))
    _, url = first_field(entry, ['code_url'])
    if url:
        links.append(('Code', url, 'fab fa-github' if 'github.com' in url else 'fas fa-code'))
    simple = [
        ('data_url', 'Data', 'fas fa-database'),
        ('project_url', 'Project', 'fas fa-globe-europe'),
        ('supplemental_url', 'Supp.', 'fas fa-file-alt'),
        ('slide_url', 'Slides', 'fas fa-desktop'),
        ('video_url', 'Video', 'fas fa-video'),
    ]
    for key, label, icon in simple:
        _, url = first_field(entry, [key])
        if url:
            links.append((label, url, icon))
    return links


def dump_markdown(output_folder, entry):
    """Save the parsed bibtex entry to the jekyll collection folder."""
    # print(entry.__dict__)
    # print(entry.type)
    year = int(entry.fields['year'])
    key = entry.key
    rank = pub_rank(entry)
    tiebraker = entry.fields['tiebraker'] if 'tiebraker' in entry.fields else 0
    filename = os.path.join(output_folder, f'{year}-{rank:02d}{tiebraker}-{key}.md')
    title = html_escape(entry.fields["title"], False).replace("{", "").replace("}","").replace("\\","")
    bib_newline = '<br/>&nbsp;&nbsp;'
    bib_venue = None

    if 'max_author_display' in entry.fields:
        max_author_display = int(entry.fields['max_author_display'])
    else:
        max_author_display = None
    authors = html_escape(extract_authors(entry.persons['author'], max_author_display))

    md = f'---\ntitle: "{title}"\n'
    md += f'year: {year}\n'
    md += f'authors: "{authors}"\n'
    venue_extra = None
    if entry.type in ['phdthesis', 'mscthesis', 'bscthesis']:
        thesis_type = {
            'phdthesis': 'PhD thesis',
            'mscthesis': "Master's thesis",
            'bscthesis': "Bachelor's thesis"
        }
        md += f'thesis_type: "{thesis_type[entry.type]}"\n'
        venue = entry.fields['school']
        bib_venue = f'school = &#123;{entry.fields["school"]}&#125;,'
    elif entry.type in ['inproceedings']:
        venue = 'In ' + entry.fields['booktitle']
        tmp = f' ({entry.fields["venue_abbreviation"]})' if 'venue_abbreviation' in entry.fields else ''
        bib_venue = 'booktitle = &#123;' + bib_escape(entry.fields['booktitle'].replace("{", "").replace("}","")) + tmp + '&#125;,'
    elif entry.type in ['article']:
        venue = entry.fields['journal']
        tmp = f' ({entry.fields["venue_abbreviation"]})' if 'venue_abbreviation' in entry.fields else ''
        bib_venue = 'journal = &#123;' + bib_escape(entry.fields['journal'].replace("{", "").replace("}","")) + tmp + '&#125;,'

        if 'volume' in entry.fields:
            venue_extra = entry.fields['volume']
            bib_venue += bib_newline + f'volume = &#123;{entry.fields["volume"]}&#125;,'
            num = None
            if 'number' in entry.fields:
                num = entry.fields['number']
                bib_venue += bib_newline + f'number = &#123;{num}&#125;,'
            if 'issue' in entry.fields:
                num = entry.fields['issue']
                bib_venue += bib_newline + f'issue = &#123;{num}&#125;,'
            if num is not None:
                venue_extra += f'({num})'

            if 'pages' in entry.fields:
                venue_extra += ':' + entry.fields['pages']
                bib_venue += bib_newline + f'pages = &#123;{entry.fields["pages"]}&#125;,'
    elif entry.type in ['inbook', 'incollection']:
        venue = 'Chapter in ' + entry.fields['booktitle']
        tmp = f' ({entry.fields["venue_abbreviation"]})' if 'venue_abbreviation' in entry.fields else ''
        bib_venue = 'booktitle = &#123;' + bib_escape(entry.fields['booktitle'].replace("{", "").replace("}","")) + tmp + '&#125;,'

        if 'publisher' in entry.fields:
            venue += ', ' + entry.fields['publisher']
            bib_venue += bib_newline + 'publisher = &#123;' + bib_escape(entry.fields["publisher"].replace("{", "").replace("}","")) + '&#125;,'

        

    venue = html_escape(venue)
    venue_extra = None if venue_extra is None else html_escape(venue_extra)
    md += f'venue: "{venue}"\n'
    
    # Venue link. Legacy `external_url` entries (mostly conference homepages) are
    # used as venue link if no explicit `venue_url` is given.
    if 'venue_url' in entry.fields:
        md += f'venue_url: {entry.fields["venue_url"]}\n'
    elif 'external_url' in entry.fields:
        md += f'venue_url: {entry.fields["external_url"]}\n'
    if 'venue_abbreviation' in entry.fields:
        md += f'venue_abbrev: {entry.fields["venue_abbreviation"]}\n'
    if venue_extra is not None:
        md += f'venue_extra: "{venue_extra}"\n'
    # Row of labelled links (only for links that exist)
    links = collect_links(entry)
    if links:
        md += 'links:\n'
        for label, url, icon in links:
            md += f'  - {{label: "{label}", url: "{yaml_escape(url)}", icon: "{icon}"}}\n'
    # Teaser image
    if 'teaser_img' in entry.fields:
        md += f'teaser_img: {entry.fields["teaser_img"]}\n'
    # BibTeX
    md += f'bib_id: {key}\n'
    bib_title = bib_escape(entry.fields["title"])  #.replace("{", "").replace("}",""))
    # The BibTeX entry always lists all authors (only the overview uses the short form)
    bib_authors = bib_escape(extract_authors(entry.persons['author'], None,
                             delimiter=' and ', abbreviate=False))
    # Cannot split this string across multiple lines (or jekyll will render additional, unwanted whitespace)
    md += f"""bib_entry: "@{entry.type}&#123;{key},{bib_newline}title = &#123;{bib_title}&#125;,{bib_newline}author = &#123;{bib_authors}&#125;,{bib_newline}{bib_venue}{bib_newline}year = &#123;{year}&#125;<br/>&#125;"\n"""

    # File closure
    md += '---\n'

    with open(filename, 'w') as f:
        f.write(md)
        print(f'* Saved {filename}')


def pub_rank(entry):
    """Return a subjective ranking to change the display order on the website."""
    if 'venue_abbreviation' in entry.fields:
        venues = {
            'TPAMI': 90,
            'CVPR' : 80,
            'ICCV' : 79,
            'ECCV' : 79,
            'NeurIPS' : 78,
            'BMVC' : 70,
            'WACV' : 70,
            'ICIAP': 40,
            'IROS' : 72,
            'ICRA' : 75,
            'TMLR' : 60,
            'MVA'  : 60,
            'ACCV' : 60,
            'ICIP' : 60,
            'AVSS' : 50,
            'TMM'  : 40,
            'ECMR' : 30,
            'ICASSP' : 30,
            'IV'   : 20,
            'CVWW' : 10,
            'ITSC' : 10,
            'EUSIPCO' : 9,
            'OAGM' : 10,
            'AIROV': 10,
            'AIRoV': 10,
        }
        v = entry.fields['venue_abbreviation']
        if v in venues:
            return venues[v]
    return 0


# def compare_bibentries(e1, e2):
#     """Sort bibtex entries by year and importance of venue"""
#     y1 = e1.fields['year']
#     y2 = e2.fields['year']
#     if y1 < y2:
#         return -1
#     elif y2 > y1:
#         return +1
#     else:
#         r1 = pub_rank(e1)
#         r2 = pub_rank(e2)
#         if r1 < r2:
#             return -1
#         elif r2 > r1:
#             return +1
#         else:
#             return 0


def parse_bibtex():
    args = parse_args()
    bibtex_data = bibtex.Parser().parse_file(args.bibtex_file)
    print(f'Dropping {len(bibtex_data.entries)} items to {args.output_folder}')
    # entries = [bibtex_data.entries[e] for e in bibtex_data.entries]
    # sorted_entries = sorted(entries, key=cmp_to_key(compare_bibentries))
    # print(sorted_entries)
    # # sorted_keys = sorted([e for e in bibtex_data.entries], key=lambda e: bibtex_data.entries[e].fields['year'], reverse=True)
    # # print(sorted_keys)

    if not os.path.exists(args.output_folder):
        os.makedirs(args.output_folder)
    #for k in sorted_keys:
    for k in bibtex_data.entries:
        dump_markdown(args.output_folder, bibtex_data.entries[k])


if __name__ == '__main__':
    parse_bibtex()

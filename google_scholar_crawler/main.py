import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


class ScholarProfile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.publications = {}
        self.in_row = False
        self.in_count = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = attrs.get('class', '').split()
        if tag == 'tr' and 'gsc_a_tr' in classes:
            self.in_row = True
            self.paper_id = None
            self.count = None
        if not self.in_row or tag != 'a':
            return
        href = attrs.get('href', '')
        if 'gsc_a_at' in classes:
            self.paper_id = parse_qs(urlsplit(href).query).get('citation_for_view', [None])[0]
        if 'gsc_a_ac' in classes:
            self.in_count = True
            self.count_text = ''
            self.has_count_link = bool(href)

    def handle_data(self, data):
        if self.in_count:
            self.count_text += data

    def handle_endtag(self, tag):
        if tag == 'a' and self.in_count:
            count = self.count_text.strip()
            if re.fullmatch(r'[0-9]+(?:,[0-9]{3})*', count):
                self.count = int(count.replace(',', ''))
            elif not count and not self.has_count_link:
                self.count = 0
            self.in_count = False
        if tag == 'tr' and self.in_row:
            if self.paper_id and self.count is not None:
                self.publications[self.paper_id] = {'num_citations': self.count}
            self.in_row = self.in_count = False


def collect_citations(html, paper_ids):
    profile = ScholarProfile()
    profile.feed(html)
    missing = set(paper_ids) - profile.publications.keys()
    if missing:
        raise ValueError('Scholar profile did not return counts for ' + ', '.join(sorted(missing)))
    return {paper_id: profile.publications[paper_id] for paper_id in paper_ids}


def main():
    parser = argparse.ArgumentParser(description='Fetch citation counts from a public Scholar profile')
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    paper_ids = json.loads(args.catalog.read_text(encoding='utf-8'))['publications']
    author_ids = {paper_id.split(':', 1)[0] for paper_id in paper_ids}
    if len(author_ids) != 1:
        parser.error('The catalog must contain at least one paper, all from the same profile.')

    query = urlencode({'user': author_ids.pop(), 'hl': 'en'})
    request = Request(f'https://scholar.google.com/citations?{query}',
                      headers={'User-Agent': 'PersonalSiteCitationUpdater/1.0'})
    try:
        # Only request the unpaginated public profile. Do not retry access challenges.
        with urlopen(request, timeout=20) as response:
            charset = response.headers.get_content_charset() or 'utf-8'
            html = response.read().decode(charset, errors='replace')
        publications = collect_citations(html, paper_ids)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Scholar update skipped; the previous snapshot is unchanged. {error}\n')

    snapshot = {'updated': datetime.now(timezone.utc).date().isoformat(), 'publications': publications}
    args.output.write_text(json.dumps(snapshot, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

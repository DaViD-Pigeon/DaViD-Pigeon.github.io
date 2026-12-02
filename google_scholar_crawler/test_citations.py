import unittest

from main import collect_citations


def row(paper_id, count, link=' href="https://scholar.google.com/scholar?cites=123"'):
    return f'''
    <tr class="gsc_a_tr">
      <td><a class="gsc_a_at" href="/citations?view_op=view_citation&amp;citation_for_view={paper_id}">Title</a></td>
      <td><a class="gsc_a_ac gs_ibl"{link}>{count}</a></td>
    </tr>
    '''


class CitationTests(unittest.TestCase):
    def test_matches_paper_id_and_parses_formatted_count(self):
        html = row('author:other', '10') + row('author:target', '<b>1,234</b>')
        self.assertEqual(collect_citations(html, ['author:target']),
                         {'author:target': {'num_citations': 1234}})

    def test_accepts_an_uncited_paper(self):
        self.assertEqual(collect_citations(row('author:paper', '', link=''), ['author:paper']),
                         {'author:paper': {'num_citations': 0}})

    def test_rejects_a_missing_or_malformed_count(self):
        for html in ['<title>Access denied</title>', row('author:paper', '')]:
            with self.subTest(html=html), self.assertRaises(ValueError):
                collect_citations(html, ['author:paper'])

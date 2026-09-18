"""PubMed record parsing.

A PubmedArticle embeds its own reference list, and every reference carries a
<PMID>, an <ArticleId IdType="doi"> and an <Author> of its own. A descendant
search (`.//ArticleId`) therefore returns the *cited* paper's identifiers as
readily as the citing one's, and the result is a plausible-looking but wrong DOI
printed beside a correct title in a report's reference list. Everything below
pins the XPaths to the citing article.
"""

from __future__ import annotations

import textwrap

from app.sources import pubmed

# A record shaped like the real thing: the article's own identifiers in
# PubmedData/ArticleIdList, and a reference whose identifiers must be ignored.
ARTICLE = textwrap.dedent("""\
    <PubmedArticleSet>
      <PubmedArticle>
        <MedlineCitation>
          <PMID>33536773</PMID>
          <Article>
            <Journal>
              <Title>Pharmacogenomics and Personalized Medicine</Title>
              <JournalIssue><PubDate><Year>2021</Year></PubDate></JournalIssue>
            </Journal>
            <ArticleTitle>CYP2C9 Variations in South Asian Populations</ArticleTitle>
            <Abstract>
              <AbstractText Label="METHODS">We genotyped 1,029 individuals.</AbstractText>
              <AbstractText Label="RESULTS">The allele was rare.</AbstractText>
            </Abstract>
            <AuthorList>
              <Author><LastName>Nizamuddin</LastName><Initials>S</Initials></Author>
              <Author><LastName>Dubey</LastName><Initials>S</Initials></Author>
            </AuthorList>
            <PublicationTypeList>
              <PublicationType>Journal Article</PublicationType>
            </PublicationTypeList>
          </Article>
          <MeshHeadingList>
            <MeshHeading><DescriptorName>India</DescriptorName></MeshHeading>
          </MeshHeadingList>
        </MedlineCitation>
        <PubmedData>
          <ArticleIdList>
            <ArticleId IdType="pubmed">33536773</ArticleId>
            <ArticleId IdType="doi">10.2147/PGPM.S272015</ArticleId>
            <ArticleId IdType="pmc">PMC7850565</ArticleId>
          </ArticleIdList>
          <ReferenceList>
            <Reference>
              <Citation>An entirely different 1998 paper.</Citation>
              <ArticleIdList>
                <ArticleId IdType="pubmed">9781965</ArticleId>
                <ArticleId IdType="doi">10.1046/j.1365-2125.1998.00721.x</ArticleId>
              </ArticleIdList>
            </Reference>
          </ReferenceList>
        </PubmedData>
      </PubmedArticle>
    </PubmedArticleSet>
    """)


class _Response:
    text = ARTICLE

    def json(self):
        raise AssertionError("efetch returns XML, not JSON")


def _parsed(monkeypatch):
    monkeypatch.setattr(pubmed.cache, "get", lambda *a, **kw: None)
    monkeypatch.setattr(pubmed.cache, "put", lambda *a, **kw: None)
    monkeypatch.setattr(pubmed, "request", lambda *a, **kw: _Response())
    return pubmed._efetch(["33536773"])["33536773"]


def test_doi_is_the_articles_own_not_a_references(monkeypatch):
    paper = _parsed(monkeypatch)
    assert paper["doi"] == "10.2147/PGPM.S272015"
    assert paper["doi"] != "10.1046/j.1365-2125.1998.00721.x"


def test_pmid_is_the_citing_article(monkeypatch):
    assert _parsed(monkeypatch)["pmid"] == "33536773"


def test_pmc_id_and_open_access_flag(monkeypatch):
    paper = _parsed(monkeypatch)
    assert paper["pmc_id"] == "PMC7850565"
    assert paper["open_access"] is True
    assert paper["pmc_url"].endswith("/PMC7850565/")


def test_authors_exclude_the_reference_list(monkeypatch):
    assert _parsed(monkeypatch)["authors"] == ["Nizamuddin S", "Dubey S"]


def test_structured_abstract_keeps_its_labels(monkeypatch):
    """The labels are what let a reader, or a summariser, tell a method from a
    result -- which is the distinction this whole service turns on."""
    abstract = _parsed(monkeypatch)["abstract"]
    assert "METHODS: We genotyped 1,029 individuals." in abstract
    assert "RESULTS: The allele was rare." in abstract


def test_year_journal_and_mesh(monkeypatch):
    paper = _parsed(monkeypatch)
    assert paper["year"] == "2021"
    assert paper["journal"] == "Pharmacogenomics and Personalized Medicine"
    assert paper["mesh_terms"] == ["India"]
    assert paper["publication_types"] == ["Journal Article"]


def test_india_relevance_reads_mesh_terms(monkeypatch):
    """A paper whose title and abstract never say "India" but which MeSH indexes
    under it is still India-relevant."""
    paper = _parsed(monkeypatch)
    blob = f"{paper['title']} {paper['abstract']} {' '.join(paper['mesh_terms'])}".lower()
    assert any(t in blob for t in pubmed.INDIA_TERMS)

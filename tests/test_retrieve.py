import json

from src import config
from src.retrieve import chunk_document, get_passage, search


def test_article_is_split_into_its_four_sections():
    doc = json.loads(config.DOCS_PATH.read_text())[0]
    sections = [p.section for p in chunk_document(doc)]
    assert sections == ["symptoms", "common_causes", "resolution", "notes"]


def test_resolution_steps_stay_in_one_passage():
    doc = json.loads(config.DOCS_PATH.read_text())[0]
    resolution = [p for p in chunk_document(doc) if p.section == "resolution"][0]
    assert "1." in resolution.text and "2." in resolution.text


def test_known_question_finds_the_right_article():
    passages = search("We keep getting 429 too many requests from the API")
    assert passages[0].doc_id == "DOC-API-001"


def test_customer_wording_finds_article_with_different_title():
    # The technical writer's example: no shared keywords with the title.
    passages = search("my deployment keeps dying right after it starts")
    assert "DOC-DEPLOY-001" in [p.doc_id for p in passages]


def test_returned_ids_resolve_to_the_real_corpus():
    for passage in search("How do I rotate an API key?"):
        assert get_passage(passage.passage_id).text == passage.text


def test_scores_are_ranked_highest_first():
    scores = [p.score for p in search("invoice is higher than expected")]
    assert scores == sorted(scores, reverse=True)


def test_irrelevant_text_returns_nothing():
    assert search("what is your favourite colour of bicycle") == []


def test_empty_text_returns_nothing():
    assert search("   ") == []


def test_invented_citation_does_not_resolve():
    assert get_passage("DOC-FAKE-999#resolution") is None


def test_context_includes_the_rest_of_a_matched_article():
    from src.retrieve import expand_to_articles, get_passage

    notes = get_passage("DOC-API-002#notes")
    context = expand_to_articles([notes])
    assert "DOC-API-002#resolution" in [p.passage_id for p in context]


def test_context_keeps_the_matched_sections_first():
    from src.retrieve import expand_to_articles, get_passage

    notes = get_passage("DOC-API-002#notes")
    assert expand_to_articles([notes])[0].passage_id == "DOC-API-002#notes"


def test_short_chat_query_adds_the_predicted_topic():
    from src.retrieve import query_for

    assert query_for("search is being rejected", "chat", "rate_limit").endswith("rate limit")


def test_email_query_is_left_as_written():
    from src.retrieve import query_for

    assert query_for("search is being rejected", "email", "rate_limit") == "search is being rejected"

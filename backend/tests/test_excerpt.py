from app.agents.excerpts import excerpt


def test_extractive_evidence_and_abstention():
    source = [
        {
            "type": "doc",
            "passage": "The test returns policy allows a refund within fourteen days of receipt.",
        }
    ]
    assert (
        excerpt(
            "According to the test returns policy, how many days after receipt are refunds allowed?", source
        )
        == source[0]["passage"] + " [1]"
    )
    assert excerpt("What was the CEO salary in 2031?", source) is None

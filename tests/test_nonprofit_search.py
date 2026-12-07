from src.nonprofit_search import ContentItem, search


def test_volunteer_search_keeps_the_content_stream_together():
    items = [
        ContentItem("r1", "donor_receipt", "Receipt", "Thanks"),
        ContentItem("v1", "volunteer_reminder", "Badge reminder", "Bring a badge"),
        ContentItem("c1", "campaign_report", "Report", "April totals"),
    ]

    result = search(items, "badge", kind="volunteer_reminder")

    assert [item.item_id for item in result] == ["v1"]

import asyncio

import mcp_server


def test_tools_registered():
    tools = asyncio.run(mcp_server.server.list_tools())
    names = {t.name for t in tools}
    assert {"decode_legal_document", "draft_reply_letter"} <= names


def test_load_text_and_missing_file():
    import pytest
    from nyaya.decoder import DecoderError

    assert mcp_server._load(text="hello").text == "hello"
    with pytest.raises(DecoderError):
        mcp_server._load(path="/no/such/file.pdf")
